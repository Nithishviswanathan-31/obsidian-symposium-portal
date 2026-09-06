# Frontend infrastructure boundary

Future HTTP utilities call FastAPI only. No Firebase browser SDK or Admin SDK here.
Public catalogue requests must use live API data with `cache: "no-store"` and no
static event array. Authentication transport and error contracts arrive with the
backend authentication phase. No client exists yet.
