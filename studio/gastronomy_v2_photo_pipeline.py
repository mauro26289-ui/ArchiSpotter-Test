"""Fallback metadata discovery; no automatic publication."""
from gastronomy_v2_photos import process_photos
from gastronomy_v2_openverse import process_openverse

def process_photo_pipeline(manifest,path,retry_failed=False,primary=None,fallback=None):
    primary=process_photos if primary is None else primary
    fallback=process_openverse if fallback is None else fallback
    state=primary(manifest,path,retry_failed=retry_failed)
    approved=set()
    for record in state.get("records",{}).values():
        candidate=record.get("reviews",{}).get(record.get("selected_candidate"),{})
        if all(candidate.get(k) is True for k in ("license_verified","visual_verified","publication_allowed")):
            approved.add(record.get("approval_key"))
    pending=dict(manifest,dishes=[row for row in manifest["dishes"] if row["approval_key"] not in approved])
    if pending["dishes"]:
        fallback(pending,path.parent/"openverse.json",retry_failed=retry_failed)
    return state
