"""ArchiSpotter city bot. Give it a city and a country; get a package ready for review.

    python studio/city_bot.py --city Viena --country Austria            # preview, no paid call
    python studio/city_bot.py --city Viena --country Austria --live     # full run

Every stage saves its progress in the output folder. Running the same command
again resumes where it stopped and never pays twice for the same work. The
paid-request budget is cumulative per city across all runs.
"""
import argparse
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from citybot.common import Budget, BudgetExhausted, load_json, save_json, slugify  # noqa: E402

DEFAULT_BUDGET = 100
DEFAULT_VISUAL_PER_ITEM = 4
STAGES = ("city", "gastronomy", "local", "stories", "photos", "monuments", "monument_texts", "guide",
          "monument_photos", "country_photo", "export")
COVER_VERSION = 2  # 2: the country cover is a panorama of the city, not a landscape of the country
MONUMENT_PHOTOS = 2  # main photo plus one more for the card's gallery
MAX_LOCAL_ROUNDS = 2


def stage_city(state, out, transport):
    from citybot.city import resolve
    state["city"] = resolve(state["input"]["city"], state["input"]["country"], transport("city"),
                            out / "research" / "city.json")


def stage_gastronomy(state, out, transport, budget, io):
    import gastronomy_v4
    gastronomy_v4.run(state["input"]["city"], state["input"]["country"], out / "gastronomy.json",
                      transport=transport("gastronomy"), max_calls=min(gastronomy_v4.MAX_PAID_CALLS, budget.remaining),
                      fetch=io.get("fetch"), allow_partial=True)


def stage_local(state, out, transport, budget, io):
    """Confirm local identity; a dish judged not local is replaced and the new one researched."""
    from citybot.local import check
    path = out / "gastronomy.json"
    for _ in range(MAX_LOCAL_ROUNDS):
        report = load_json(path)
        replaced = check(report, transport("local"), save=lambda: save_json(path, report))
        save_json(path, report)
        if not replaced:
            return
        state.setdefault("replaced_not_local", []).extend(replaced)
        stage_gastronomy(state, out, transport, budget, io)


def stage_stories(state, out, transport, io):
    from citybot.stories import review_withheld
    path = out / "gastronomy.json"
    report = load_json(path)
    for dish in report.get("dishes", []):
        dish["city"] = state["city"]["names"]["en"]
    state["stories_restored"] = review_withheld(report, transport("stories"), save=lambda: save_json(path, report),
                                                **({"fetch": io["fetch"]} if io.get("fetch") else {}))
    save_json(path, report)


def apply_photo_edits(report, redo=(), use=(), monuments=None, drop=(), pages=(), fetch=None):
    """Editor decisions from the command line: reject a photo, pick a listed candidate, or leave a
    monument out of the package. Dishes and monuments are found by any of their names."""
    from citybot.photos import reject_photo, use_page, use_photo
    from gastronomy_v4_sources import loose
    items = {loose(d["name"]): d for d in report.get("dishes", [])}
    for m in (monuments or {}).get("monuments", []):
        for name in m["names"].values():
            items.setdefault(loose(name), m)
    cover = (monuments or {}).get("country_photo")
    if cover:  # the country cover is edited by the country's name
        for name in (cover["name"], cover["english_name"]):
            items.setdefault(loose(name), cover)

    def item(name):
        if loose(name) not in items:
            raise ValueError(f"Nothing called {name!r}; dishes and monuments: "
                             + ", ".join(dict.fromkeys(i.get("names", {}).get("es") or i["name"] for i in items.values())))
        return items[loose(name)]
    for name in redo:
        reject_photo(item(name))
    for pair in use:
        name, _, candidate = pair.rpartition("=")
        if not name or not candidate:
            raise ValueError(f"Use NAME=CANDIDATE_ID, got {pair!r}")
        use_photo(item(name.strip()), candidate.strip())
    seen = set()
    for pair in pages:  # "Name=Commons file page"; a second page for the same name joins its gallery
        name, _, url = pair.partition("=")
        if not name.strip() or not url.strip():
            raise ValueError(f"Use NAME=COMMONS_FILE_PAGE, got {pair!r}")
        found = item(name.strip())
        use_page(found, url.strip(), extra=id(found) in seen, **({"fetch": fetch} if fetch else {}))
        seen.add(id(found))
    for name in drop:
        found = item(name)
        if found.get("kind") != "monument":
            raise ValueError(f"{name!r} is not a monument")
        found["dropped"] = True


def stage_photos(state, out, transport, visual_per_item, io, edits=None):
    from citybot.photos import choose_photo
    path = out / "gastronomy.json"
    report = load_json(path)
    edits = edits or {}
    mpath = out / "monuments.json"
    monuments = load_json(mpath)
    apply_photo_edits(report, edits.get("redo", ()), edits.get("use", ()), monuments, edits.get("drop", ()),
                      edits.get("pages", ()), io.get("commons"))
    save_json(path, report)
    if monuments:
        save_json(mpath, monuments)
    paid = transport("photos") if visual_per_item > 0 else None
    for dish in report.get("dishes", []):
        dish["kind"] = "dish"
        choose_photo(dish, state["city"]["names"]["local"], paid, visual_per_item,
                     save=lambda: save_json(path, report), **({"search": io["search"]} if io.get("search") else {}))
    state["photos"] = {d["name"]: d.get("photo_status") for d in report.get("dishes", [])}


def monument_state(state, out):
    data = load_json(out / "monuments.json") or {}
    data["city"] = state["city"]
    return data, lambda: save_json(out / "monuments.json", data)


def stage_monuments(state, out, transport):
    from citybot.monuments import preview_facts, select
    data, save = monument_state(state, out)
    data.setdefault("preview", preview_facts(state["city"]))
    select(data, transport("monuments"), save, data["preview"]["here"], data["preview"]["all"])
    save()


def stage_monument_texts(state, out, transport):
    from citybot.monuments import research
    data, save = monument_state(state, out)
    for m in data.get("monuments", []):
        if m.get("dropped"):
            continue
        try:
            research(m, state["city"], transport("monument_texts"), save)
        except (ValueError, RuntimeError) as exc:
            if isinstance(exc, BudgetExhausted):
                raise
            m["text_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            save()


def stage_guide(state, out, transport):
    from citybot.monuments import guide
    data, save = monument_state(state, out)
    if (data.get("preview") or {}).get("guide"):
        data["guide"] = {"status": "kept_hand_written"}
    else:
        guide(data, transport("guide"), save)
    save()


def stage_monument_photos(state, out, transport, visual_per_item, io):
    from citybot.photos import choose_photo
    data, save = monument_state(state, out)
    per_item = visual_per_item + 2 if visual_per_item > 0 else 0  # two photos per monument
    paid = transport("monument_photos") if per_item > 0 else None
    for m in data.get("monuments", []):
        if not m.get("dropped"):
            choose_photo(m, state["city"]["names"]["local"], paid, per_item, save=save, want=MONUMENT_PHOTOS,
                         **({"search": io["search"]} if io.get("search") else {}))
    state["monument_photos"] = {m["names"]["es"]: m.get("photo_status") for m in data.get("monuments", [])}


def stage_country_photo(state, out, transport, visual_per_item, io):
    """A cover for a country the app does not show yet: a panorama of the city, different from every
    dish and monument photo."""
    from citybot.monuments import preview_facts
    from citybot.photos import choose_photo
    data, save = monument_state(state, out)
    city = state["city"]
    if "country_card" not in (data.get("preview") or {}):  # runs saved before covers existed
        data.setdefault("preview", {})["country_card"] = preview_facts(city)["country_card"]
    if data["preview"]["country_card"]:
        data.pop("country_photo", None)
        save()
        return
    old = data.get("country_photo") or {}
    if old.get("cover") != COVER_VERSION:  # covers searched with an earlier brief are searched again
        data["country_photo"] = {"kind": "country", "cover": COVER_VERSION, "name": city["names"]["local"],
                                 "english_name": city["names"]["en"],
                                 "description": "panorama of " + city["names"]["en"] + ", " + city["country_names"]["en"],
                                 "photo_rejected": list(old.get("photo_rejected", []))
                                 + ([old["photo"]["id"]] if old.get("photo") else [])}
    item = data["country_photo"]
    report = load_json(out / "gastronomy.json") or {}
    used = [c["id"] for m in data.get("monuments", []) for c in m.get("photo_candidates", [])]
    used += [c["id"] for d in report.get("dishes", []) for c in d.get("photo_candidates", [])]
    item["photo_exclude"] = sorted(set(used))
    per_item = visual_per_item + 2 if visual_per_item > 0 else 0
    choose_photo(item, city["names"]["en"], transport("country_photo") if per_item else None, per_item, save=save,
                 **({"search": io["search"]} if io.get("search") else {}))
    save()


def stage_export(state, out, io, leave_out=False):
    from citybot.export import export
    report = load_json(out / "gastronomy.json")
    monuments = load_json(out / "monuments.json")
    state["summary"] = export(state, report, out / "package", monuments=monuments, leave_out=leave_out,
                              **{k: io[k] for k in ("download", "convert") if io.get(k)})
    save_json(out / "gastronomy.json", report)
    if monuments:
        save_json(out / "monuments.json", monuments)


def run(city, country, out, transport, budget_limit=DEFAULT_BUDGET, visual_per_item=DEFAULT_VISUAL_PER_ITEM, io=None,
        photo_edits=None, leave_out_unready=False):
    """io: optional network functions (fetch, search, download, convert), replaced in tests.
    photo_edits: {"redo": [names], "use": ["name=candidate id"], "drop": [monument names]} decided by an editor."""
    io = io or {}
    out = Path(out)
    state = load_json(out / "state.json") or {"input": {"city": city, "country": country}, "stages": {}}
    from gastronomy_v4_sources import loose
    # "lisbon" and "Lisbon" are the same destination: compare loosely, keep the first spelling.
    if (loose(state["input"]["city"]), loose(state["input"]["country"])) != (loose(city), loose(country)):
        raise ValueError("This output folder belongs to another destination: "
                         f"{state['input']['city']}, {state['input']['country']}")
    budget = Budget(out / "research" / "budget.json", budget_limit)

    def paid(stage):
        return budget.wrap(transport, stage)

    def persist():
        state["paid_requests"] = {"spent": budget.spent, "limit": budget_limit, "by_stage": budget.data["by_stage"]}
        save_json(out / "state.json", state)

    steps = {"city": lambda: stage_city(state, out, paid),
             "gastronomy": lambda: stage_gastronomy(state, out, paid, budget, io),
             "local": lambda: stage_local(state, out, paid, budget, io),
             "stories": lambda: stage_stories(state, out, paid, io),
             "photos": lambda: stage_photos(state, out, paid, visual_per_item, io, photo_edits),
             "monuments": lambda: stage_monuments(state, out, paid),
             "monument_texts": lambda: stage_monument_texts(state, out, paid),
             "guide": lambda: stage_guide(state, out, paid),
             "monument_photos": lambda: stage_monument_photos(state, out, paid, visual_per_item, io),
             "country_photo": lambda: stage_country_photo(state, out, paid, visual_per_item, io),
             "export": lambda: stage_export(state, out, io, leave_out_unready)}
    for name in STAGES:
        if name == "city" and state["stages"].get("city", {}).get("status") == "done":
            continue  # the destination never changes once recognised
        if name != "city" and not state.get("city"):
            break
        try:
            steps[name]()
            state["stages"][name] = {"status": "done"}
        except BudgetExhausted as exc:
            state["stages"][name] = {"status": "budget_exhausted", "error": str(exc)}
        except Exception as exc:  # keep going: a later stage may still produce a useful partial package
            state["stages"][name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}",
                                     "trace": traceback.format_exc(limit=4)}
            if name == "city":
                persist()
                raise
        persist()
    return state


def main(argv=None):
    p = argparse.ArgumentParser(description="Complete ArchiSpotter city package from a city and a country.")
    p.add_argument("--city", required=True)
    p.add_argument("--country", required=True)
    p.add_argument("--output", help="Output folder (default studio-output/<city>-<country>)")
    p.add_argument("--live", action="store_true", help="Make paid API calls; without it nothing is spent")
    p.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="Total paid requests for this city, across runs")
    p.add_argument("--visual-per-item", type=int, default=DEFAULT_VISUAL_PER_ITEM,
                   help="Paid photo checks per dish in one run, two more per monument (0 = propose unverified photos)")
    p.add_argument("--redo-photo", action="append", default=[], metavar="DISH",
                   help="Reject the current photo of a dish or monument and pick the next best (repeatable)")
    p.add_argument("--use-photo", action="append", default=[], metavar="DISH=ID",
                   help="Use a specific candidate listed in review.html (repeatable)")
    p.add_argument("--use-page", action="append", default=[], metavar="NAME=COMMONS_PAGE",
                   help="Use a Wikimedia Commons file page as the photo; again for the same name adds a second photo")
    p.add_argument("--drop-monument", action="append", default=[], metavar="NAME",
                   help="Leave a monument out of the package (repeatable)")
    p.add_argument("--leave-out-unready", action="store_true",
                   help="Unattended runs: leave out dishes that still need an editor, if at least 3 good ones remain")
    a = p.parse_args(argv)
    city, country = a.city.strip(), a.country.strip()
    if not city or not country or a.budget < 0 or a.visual_per_item < 0:
        p.error("City and country are required; budgets must be nonnegative")
    out = Path(a.output or f"studio-output/{slugify(city, country)}")
    if not a.live:
        print(f"Preview only, no paid request. Destination: {city}, {country}")
        print(f"Output folder: {out}. At most {a.budget} paid requests for this city. Add --live to run.")
        return 0
    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set.", file=sys.stderr)
        return 2
    from gastronomy_v4_api import paid_request

    def transport(payload):  # retry transient server errors; the budget counts one logical request
        return paid_request(payload, max_attempts=3)

    state = run(city, country, out, transport, a.budget, a.visual_per_item,
                photo_edits={"redo": a.redo_photo, "use": a.use_photo, "drop": a.drop_monument, "pages": a.use_page},
                leave_out_unready=a.leave_out_unready)
    for name in STAGES:
        info = state["stages"].get(name, {"status": "not_run"})
        print(f"{name:11} {info['status']}" + (f"  {info['error']}" if info.get("error") else ""))
    summary = state.get("summary") or {}
    print(f"Paid requests: {state.get('paid_requests', {}).get('spent')} of {a.budget}"
          f" {state.get('paid_requests', {}).get('by_stage')}")
    if summary:
        print("READY TO PUBLISH" if summary["ready_to_publish"] else "NEEDS REVIEW")
        for issue in summary["issues"]:
            print(" -", issue)
    print_details(out)
    print_monuments(out)
    return 0


def print_details(out):
    """Explain each dish in the log, so a run can be diagnosed without downloading the artifact."""
    report = load_json(Path(out) / "gastronomy.json") or {}
    print("\nDetails:")
    for d in report.get("dishes", []):
        local = d.get("local_identity") or {}
        photo = d.get("photo") or {}
        visual = photo.get("visual") or {}
        story = d.get("story_model_check") or {}
        print(f"* {d['name']} ({d.get('category')})")
        print(f"    local: {local.get('verdict')} (model said {local.get('model_verdict')}, attempts {local.get('attempts')})"
              f" evidence={local.get('evidence') or local.get('model_evidence') or '-'}")
        if local.get("explanation"):
            print(f"    local reason: {local['explanation']}")
        print(f"    photo: {d.get('photo_status')} quality={visual.get('quality')} id={photo.get('id')} {photo.get('page', '')}")
        if visual.get("reason"):
            print(f"    photo reason: {visual['reason']}")
        cands = d.get("photo_candidates", [])
        errors = [c.get("visual_error") for c in cands if c.get("visual_error")]
        verdicts = [c["visual"]["verdict"] for c in cands if c.get("visual")]
        print(f"    photo search: {len(cands)} candidates, round {d.get('photo_search_round', 1)},"
              f" verdicts {verdicts}, check errors {errors}, search errors {d.get('photo_search_errors', [])}")
        print(f"    story: {d.get('story_type')} / {d.get('history_publication_status') or d.get('story_check')}"
              + (f" / check: {story.get('status')}: {story.get('explanation', '')[:160]}" if story else ""))
        web = d.get("story_web_check")
        if web:
            print(f"    story web check: {web.get('status')} sources={len(web.get('sources', []))}"
                  f" {web.get('reason') or web.get('error') or ''}")


def print_monuments(out):
    data = load_json(Path(out) / "monuments.json") or {}
    if not data:
        return
    print("\nMonuments:" + (f" (already in the app: {', '.join(data['preview']['here'])})"
                            if (data.get("preview") or {}).get("here") else ""))
    for m in data.get("monuments", []):
        photo = m.get("photo") or {}
        print(f"* {m['names']['es']} / {m['names']['local']} · {m['meta']['es']}" + (" [dropped]" if m.get("dropped") else ""))
        print(f"    text: {m.get('text_status')} sources={len(m.get('sources', []))} changes={len(m.get('check_changes', []))}"
              + (f" error={m['text_error']}" if m.get("text_error") else ""))
        print(f"    photo: {m.get('photo_status')} quality={(photo.get('visual') or {}).get('quality')} id={photo.get('id')}"
              f" extra={[p['id'] for p in m.get('extra_photos', [])]} candidates={len(m.get('photo_candidates', []))}"
              f" search errors {m.get('photo_search_errors', [])}")
    for r in data.get("rejected_monuments", []):
        print(f"  rejected: {r['name']} ({r['reason']})")
    cover = data.get("country_photo")
    if cover:
        photo = cover.get("photo") or {}
        print(f"Country cover: {cover.get('photo_status')} quality={(photo.get('visual') or {}).get('quality')}"
              f" id={photo.get('id')} {photo.get('page', '')}")
    g = data.get("guide") or {}
    print(f"Guide: {g.get('status')} sources={len(g.get('sources', []))} changes={len(g.get('changes', []))}")


if __name__ == "__main__":
    raise SystemExit(main())
