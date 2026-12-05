# Anchor review UI source mirror

This is the application source of the existing phone review UI, provided so
teammates and their agents can inspect the collection process. The live cloud
review site is unchanged. Collection is closed for the current Assignment 4
analysis; this mirror does not open a new round or accept any extra records.

Provider hosting metadata, credentials, `.dev.vars`, local databases,
`node_modules` and deployment archives are excluded. The original managed Sites
checkout remains separate. Publishing a new copy, creating an account/token or
changing the live site requires the owner's explicit authorization.

Core files: `app/review-app.tsx`, `app/review-widgets.tsx`,
`lib/review-service.ts`, `lib/review-ui-state.ts`, the API routes, SQL schema and
`app/data/review-batch.json`. The batch is fictional source material, not human
acceptance evidence; accepted records remain in the main project's data folder.

The service/navigation tests use built-in Node facilities and temporary fixtures:

```powershell
cd review_cloud
node --experimental-strip-types --test tests/review-service.test.ts tests/review-ui-state.test.ts
```

The original framework build helpers are retained for source context and may
expect a configured Sites development environment. They do not provide hosting
credentials. For the actual AI product, use the main repository's Python/Compose
setup and knowledge base rather than this ancillary review UI.
