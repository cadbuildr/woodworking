import React from "react";
import ReactDOM from "react-dom/client";
import { type KernelDag } from "@cadbuildr/cad-kernel-r3f";
import {
  initializeCadPyodideRuntime,
  runCadPythonCode,
  type PyodideLike,
} from "@cadbuildr/cad-pyodide-runtime";
import {
  CadbuildrProvider,
  CadbuildrViewer,
  type SerializedMeshPayload,
} from "@cadbuildr/sdk-react";

import { BuiltViewer } from "./BuiltViewer";
import { resolveKernelApiBaseUrl } from "./kernelApiEnv";
import {
  FOUNDATION_WHEEL_URL,
  KEYLESS_TOKEN,
  ON_CADBUILDR_SITE,
  builtFileUrl,
  keylessFetch,
  loadBuiltManifest,
  loadBuiltMesh,
  siteUrl,
  type BuiltManifest,
} from "./site";
import { LOCAL_WHEELS_URL_SEGMENT, WOODWORKING_WHEEL_FILE } from "./wheels";
import examplesManifest from "./examples.json";
import "./styles.css";

const DEMO_LOG = "[wood-joints-demo]";

function demoLog(message: string, detail?: Record<string, unknown> | null): void {
  if (detail != null) {
    console.info(DEMO_LOG, message, detail);
  } else {
    console.info(DEMO_LOG, message);
  }
}

function demoError(message: string, detail?: unknown): void {
  console.error(DEMO_LOG, message, detail);
}

type DemoExample = {
  id: string;
  title: string;
  description: string;
  python: string;
  group?: string;
};

const EXAMPLES: DemoExample[] = examplesManifest.examples;
const JOINTS = EXAMPLES.filter((e) => e.group !== "assembly");
const ASSEMBLIES = EXAMPLES.filter((e) => e.group === "assembly");

const FOUNDATION_IMPORT_PATH = "cadbuildr.foundation";
const FOUNDATION_DAG_UTILS_PATH = `${FOUNDATION_IMPORT_PATH}.dag_utils`;
const WOODWORKING_IMPORT_PATH = "cadbuildr.woodworking";

function localWheelUrl(fileName: string): string {
  return siteUrl(`${LOCAL_WHEELS_URL_SEGMENT}/${fileName}`);
}

/** The Foundation wheel the in-browser path installs: the released wasm
 *  wheel (see site.ts). VITE_FOUNDATION_WHEEL_URL overrides it, for work on
 *  Foundation itself only; never ship a site with a locally-built wheel. */
function resolveFoundationWheelUrl(): string {
  const fromEnv = (import.meta.env.VITE_FOUNDATION_WHEEL_URL as string | undefined)?.trim();
  return fromEnv || FOUNDATION_WHEEL_URL;
}

function resolveWoodworkingWheelUrl(): string {
  const fromEnv = (import.meta.env.VITE_WOODWORKING_WHEEL_URL as string | undefined)?.trim();
  return fromEnv || localWheelUrl(WOODWORKING_WHEEL_FILE);
}

/** Viewer scene background: warm paper, matching the poster page. */
const SCENE_BG = "#f2f0e9";

/** Foundation / kernel STLs are Z-up; R3F is Y-up. */
const MESH_SCENE_POSITION: [number, number, number] = [0, 0, 0];
const CAD_Z_UP_TO_Y_UP: [number, number, number] = [-Math.PI / 2, 0, 0];

/** Pyodide runtime patches `builtins.show`; rebind foundation exports so
 *  `from … import show` still captures the DAG. */
function buildFoundationShowRebindScript(): string {
  return `
import builtins
from importlib import import_module

_root = import_module(${JSON.stringify(FOUNDATION_IMPORT_PATH)})
_dag_utils = import_module(${JSON.stringify(FOUNDATION_DAG_UTILS_PATH)})
_hook = builtins.show
_root.show = _hook
_dag_utils.show = _hook
`.trim();
}

function buildWheelInstallScript(wheelUrl: string, importPath: string): string {
  return `
import importlib
import micropip

try:
    importlib.import_module(${JSON.stringify(importPath)})
except Exception:
    await micropip.install(${JSON.stringify(wheelUrl)}, deps=False)
    importlib.import_module(${JSON.stringify(importPath)})
`.trim();
}

function TileGrid({
  title,
  examples,
  activeId,
  onSelect,
}: {
  title: string;
  examples: DemoExample[];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <section className="poster-section">
      <h2 className="poster-section-title">{title}</h2>
      <div className="poster-grid">
        {examples.map((example) => (
          <button
            key={example.id}
            type="button"
            className={`poster-tile ${example.id === activeId ? "active" : ""}`}
            onClick={() => onSelect(example.id)}
          >
            <span className="poster-tile-title">{example.title}</span>
            <span className="poster-tile-code">
              {example.python.split("import ").pop()?.split("\n")[0]}
            </span>
            <span className="poster-tile-description">{example.description}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

function App() {
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [dag, setDag] = React.useState<KernelDag | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [runtimeReady, setRuntimeReady] = React.useState(false);
  const [showCode, setShowCode] = React.useState(false);
  const [xray, setXray] = React.useState(false);
  // The examples built when the site was published: undefined until the page
  // knows, null when this copy of the site has none.
  const [built, setBuilt] = React.useState<BuiltManifest | null | undefined>(undefined);
  const [builtMesh, setBuiltMesh] = React.useState<{
    id: string;
    mesh: SerializedMeshPayload;
  } | null>(null);
  // Python is only downloaded once an example has to run in the browser.
  const [runtimeWanted, setRuntimeWanted] = React.useState(false);
  const pyodideRef = React.useRef<PyodideLike | null>(null);
  const runCounterRef = React.useRef(0);
  const viewerRef = React.useRef<HTMLDivElement | null>(null);

  const activeExample = EXAMPLES.find((e) => e.id === activeId) ?? null;

  const kernelApiBaseUrl = resolveKernelApiBaseUrl();
  const keyId = (import.meta.env.VITE_CADBUILDR_KEY_ID as string | undefined)?.trim();
  const sessionToken = (
    import.meta.env.VITE_CADBUILDR_SESSION_TOKEN as string | undefined
  )?.trim();
  // On its own CADbuildr site the page needs no key.
  const viewerConfigured = Boolean(keyId || sessionToken) || ON_CADBUILDR_SITE;
  const viewerAuth = sessionToken
    ? { sessionToken }
    : keyId && !ON_CADBUILDR_SITE
      ? { keyId }
      : { sessionToken: KEYLESS_TOKEN, fetchImpl: keylessFetch };

  const builtEntry = React.useMemo(
    () => (built && activeId ? built.entries.find((entry) => entry.id === activeId) ?? null : null),
    [built, activeId]
  );

  React.useEffect(() => {
    let cancelled = false;
    void loadBuiltManifest().then((manifest) => {
      if (!cancelled) setBuilt(manifest);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    if (!builtEntry) return;
    let cancelled = false;
    loadBuiltMesh(builtEntry)
      .then((mesh) => {
        if (!cancelled) setBuiltMesh({ id: builtEntry.id, mesh });
      })
      .catch((loadError) => {
        if (cancelled) return;
        // Without its built mesh the example runs in the browser instead.
        demoError("built mesh failed to load", loadError);
        setBuilt((current) =>
          current
            ? { ...current, entries: current.entries.filter((entry) => entry.id !== builtEntry.id) }
            : current
        );
      });
    return () => {
      cancelled = true;
    };
  }, [builtEntry]);

  React.useEffect(() => {
    if (activeExample && built !== undefined && !builtEntry) setRuntimeWanted(true);
  }, [activeExample, built, builtEntry]);

  React.useEffect(() => {
    if (!runtimeWanted) return;
    let cancelled = false;

    async function bootstrapRuntime() {
      try {
        demoLog("bootstrap: initializing Pyodide runtime");
        const pyodide = await initializeCadPyodideRuntime({
          // The runtime installs `<name><version>`; a wheel URL with "*" installs that wheel.
          packages: { foundation: "*", foundationPackageName: resolveFoundationWheelUrl() },
          foundationImportPath: FOUNDATION_IMPORT_PATH,
        });
        if (cancelled) {
          return;
        }

        await pyodide.runPythonAsync(buildFoundationShowRebindScript());
        await pyodide.runPythonAsync(
          buildWheelInstallScript(resolveWoodworkingWheelUrl(), WOODWORKING_IMPORT_PATH)
        );
        if (cancelled) {
          return;
        }

        pyodideRef.current = pyodide;
        setRuntimeReady(true);
        demoLog("bootstrap: ready", {
          foundation: resolveFoundationWheelUrl(),
          woodworkingWheel: resolveWoodworkingWheelUrl(),
          kernelApiBaseUrl,
        });
      } catch (runtimeError) {
        if (cancelled) {
          return;
        }
        const message = runtimeError instanceof Error ? runtimeError.message : String(runtimeError);
        demoError("bootstrap failed", runtimeError);
        setError(message);
      }
    }

    void bootstrapRuntime();
    return () => {
      cancelled = true;
    };
  }, [runtimeWanted]);

  React.useEffect(() => {
    // A built example is drawn from its file; nothing to run.
    if (!activeExample || built === undefined || builtEntry) {
      return;
    }
    if (!runtimeReady || !pyodideRef.current) {
      return;
    }

    const runId = ++runCounterRef.current;
    let cancelled = false;

    async function runExample() {
      try {
        setError(null);
        setDag(null);
        demoLog("runExample: executing Python", { runId, activeId });

        const result = await runCadPythonCode(
          pyodideRef.current as PyodideLike,
          (activeExample as DemoExample).python,
          {
            foundationImportPath: FOUNDATION_IMPORT_PATH,
            foundationDagUtilsPath: FOUNDATION_DAG_UTILS_PATH,
          }
        );

        if (cancelled || runId !== runCounterRef.current) {
          return;
        }
        setDag((result.dag as KernelDag | null) ?? null);
      } catch (runError) {
        if (cancelled || runId !== runCounterRef.current) {
          return;
        }
        const message = runError instanceof Error ? runError.message : String(runError);
        demoError("runExample: Python failed", runError);
        setError(message);
      }
    }

    void runExample();

    return () => {
      cancelled = true;
    };
  }, [activeExample, activeId, runtimeReady, built, builtEntry]);

  const selectExample = (id: string) => {
    setActiveId(id);
    // The viewer lives right under the header — bring it into view.
    requestAnimationFrame(() => {
      viewerRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  };

  const closeViewer = () => {
    setActiveId(null);
    setDag(null);
    setError(null);
  };



  const shownBuilt = builtEntry && builtMesh?.id === builtEntry.id ? builtMesh.mesh : null;
  const busy = activeExample && !dag && !error;

  return (
    <div className="poster-shell">
      <header className="poster-header">
        <h1>J O I N E R Y</h1>
        <p>
          Classic wood joints as CADbuildr code — each interface places the
          boards <em>and</em> cuts them. Pick a joint or a whole assembly and
          it takes shape right here.
        </p>
      </header>

      {activeExample ? (
        <div className="viewer-card" ref={viewerRef}>
          <div className="viewer-card-header">
            <div className="viewer-card-heading">
              <h2>{activeExample.title}</h2>
              <p>{activeExample.description}</p>
            </div>
            <div className="viewer-card-controls">
              <button
                type="button"
                className={`pill-button ${xray ? "active" : ""}`}
                onClick={() => setXray(!xray)}
              >
                X-ray
              </button>
              <button
                type="button"
                className={`pill-button ${showCode ? "active" : ""}`}
                onClick={() => setShowCode(!showCode)}
              >
                {"{ } Code"}
              </button>
              <button
                type="button"
                className="pill-button"
                onClick={closeViewer}
                aria-label="Close viewer"
              >
                ✕
              </button>
            </div>
          </div>

          <div className="viewer-card-stage">
            {error ? (
              <div className="viewer-overlay" role="alert">
                <pre>{error}</pre>
              </div>
            ) : null}
            {runtimeWanted && !builtEntry && !runtimeReady && !error ? (
              <div className="viewer-overlay" role="status">
                <span>Warming up the Python runtime…</span>
              </div>
            ) : null}
            {(builtEntry ? !shownBuilt : built === undefined || (runtimeReady && busy)) && !error ? (
              <div className="viewer-overlay" role="status">
                <span>Cutting the joinery…</span>
              </div>
            ) : null}
            {builtEntry || built === undefined ? (
              shownBuilt && builtEntry ? (
                <>
                  <BuiltViewer
                    modelKey={builtEntry.id}
                    meshPayload={shownBuilt}
                    background={SCENE_BG}
                    cameraPosition={[420, 320, 420]}
                    fov={40}
                    xray={xray}
                    meshPosition={MESH_SCENE_POSITION}
                    meshRotation={CAD_Z_UP_TO_Y_UP}
                  />
                  <nav className="built-downloads" aria-label="Download this model">
                    {builtEntry.artifacts.step ? (
                      <a href={builtFileUrl(builtEntry.artifacts.step)} download>
                        STEP
                      </a>
                    ) : null}
                    {builtEntry.artifacts.glb ? (
                      <a href={builtFileUrl(builtEntry.artifacts.glb)} download>
                        GLB
                      </a>
                    ) : null}
                  </nav>
                </>
              ) : null
            ) : viewerConfigured ? (
              <CadbuildrProvider
                baseUrl={kernelApiBaseUrl}
                {...viewerAuth}
                projectKey="woodworking"
              >
                <CadbuildrViewer
                  dag={dag}
                  background={SCENE_BG}
                  cameraPosition={[420, 320, 420]}
                  fov={40}
                  xray={xray}
                  autoFit
                  showTree
                  treeTitle="Parts"
                  meshPosition={MESH_SCENE_POSITION}
                  meshRotation={CAD_Z_UP_TO_Y_UP}
                  onRender={(meta) => {
                    demoLog("CadbuildrViewer: render ready", meta);
                    setError(null);
                  }}
                  onError={(meshError) => {
                    demoError("CadbuildrViewer: render failed", meshError);
                    setError(meshError.message);
                  }}
                />
              </CadbuildrProvider>
            ) : (
              <div className="viewer-overlay" role="alert">
                <pre>
                  Viewer not configured: set VITE_CADBUILDR_KEY_ID (publishable
                  partner key) or VITE_CADBUILDR_SESSION_TOKEN in .env — see
                  .env.example.
                </pre>
              </div>
            )}
          </div>

          {showCode ? <pre className="viewer-card-code">{activeExample.python}</pre> : null}
        </div>
      ) : null}

      <TileGrid title="Joints" examples={JOINTS} activeId={activeId} onSelect={selectExample} />
      <TileGrid
        title="Assemblies"
        examples={ASSEMBLIES}
        activeId={activeId}
        onSelect={selectExample}
      />

      <footer className="poster-footer">
        <a
          className="powered-by"
          href="https://cadbuildr.com"
          target="_blank"
          rel="noreferrer"
        >
          <img
            src={siteUrl("cadbuildr-logo.svg")}
            alt="CADbuildr"
            width={22}
            height={22}
          />
          <span>Powered by CADbuildr</span>
        </a>
        {runtimeWanted && !runtimeReady && !error ? <span> — loading Python runtime…</span> : null}
      </footer>
    </div>
  );
}

// Avoid StrictMode: dev double-mount fires duplicate kernel-api renders.
ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(<App />);
