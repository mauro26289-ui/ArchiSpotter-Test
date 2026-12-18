"""ArchiSpotter city bot: give it a city and a country, get a complete city package.

Stages (each one saves its progress, so a rerun resumes without paying twice):
  1. city        - recognise the destination, names in es/en/it, ISO code, coordinates
  2. gastronomy  - five dishes with descriptions and sourced stories (reuses gastronomy_v4)
  3. stories     - model check of stories the keyword screening could not confirm
  4. photos      - Wikimedia Commons search + license metadata + visual check
  5. export      - a package ready for preview/ plus a review page
"""
