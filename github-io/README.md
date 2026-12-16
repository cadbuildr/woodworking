# JOINERY: the wood joints demo

A static page for the `cadbuildr.woodworking` library: pick a joint or a whole
assembly and look at it in 3D, hide parts, see through it, read its code,
download it as STEP or GLB. Live at
<https://cadbuildr--woodworking.cadbuildr.io> and
<https://cadbuildr.github.io/woodworking/>.

The examples are the snippets in `src/examples.json`. The Python test suite
(`tests/test_demo_examples.py`) runs every snippet, so a broken one fails CI
before it breaks the page.

## How a model gets on the page

1. **Built when the site is published.** The CADbuildr CLI runs every example
   and writes, per example, a mesh, a GLB, a STEP zip and a thumbnail, plus a
   `manifest.json` that lists them. The page reads `cadbuildr/manifest.json`
   and draws `cadbuildr/<id>/mesh.json`: no Python download, no kernel call.

2. **In the browser, for an example with no built mesh.** The page starts
   Pyodide, installs Foundation (its wasm wheel, see `src/site.ts`) and this
   repo's `cadbuildr-woodworking` wheel from `public/local-wheels/`, runs the
   snippet and asks the CADbuildr kernel API for the mesh. On the project's
   own site (`cadbuildr--woodworking.cadbuildr.io`) that needs no key; on
   GitHub Pages it uses the publishable key in `.env.production`. Examples
   that need `cadbuildr-stdlib` (pocket screws, the base cabinet) only work
   from a built mesh: the page does not install it.

## Develop

```bash
cd github-io
npm install
npm run sync-wheels   # builds ../dist/*.whl and copies it into public/local-wheels/
npm run dev           # http://localhost:3008
```

Viewer auth for the in-browser path on localhost (see `.env.example`):
`VITE_CADBUILDR_KEY_ID` or `VITE_CADBUILDR_SESSION_TOKEN`.
`VITE_FOUNDATION_WHEEL_URL` overrides the Foundation wheel, for work on
Foundation itself only.

## Publish

A push to `main` publishes the site: `.github/workflows/site.yml` builds the
wheel, the examples' files and the page, and commits `dist/` to the `gh-pages`
branch. GitHub Pages serves that branch, and the CADbuildr site host publishes
it (`[tool.cadbuildr.project.site]` in `../pyproject.toml`). URLs in the build
are relative, so the same files work at a domain root and under a path.

The same build by hand, from the repository root, in an environment that has
this package and `cadbuildr-stdlib` installed, with the CADbuildr CLI
(`cadbuildr-cli[mcp]`, then `cadbuildr mcp --install-browser` once):

```bash
cd github-io
npm ci
npm run sync-wheels
npm run examples                # src/examples.json -> .examples/<id>.py
(cd .. && cadbuildr artifact build github-io/.examples/*.py -o github-io/public/cadbuildr)
npm run build                   # -> dist/
```
