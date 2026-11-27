# Final Round Architecture

`SafetyAlert (internal) → specialty_matching_service (internal) → specialty + location only → Nominatim/Overpass → provider_ranking_service → UI`.

The alert CTA passes only `patientId`, `alertId`, and trigger. The API resolves risk, confidence, and medicines internally. Nominatim receives the user's location; Overpass receives specialty, coordinates, and radius. Neither service receives a patient identifier or medical content. Successful geocoding and search responses are cached for ten minutes.
