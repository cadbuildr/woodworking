/**
 * Draws an example that was built when the site was published: its mesh is a
 * file of the site, so nothing runs and nothing is asked of the kernel. The
 * parts list hides and shows parts, like the live viewer's.
 */
import { Bounds, OrbitControls } from "@react-three/drei";
import { Canvas } from "@react-three/fiber";
import {
  CadbuildrPartsTree,
  MeshGroup,
  type SerializedMeshPayload,
} from "@cadbuildr/sdk-react";
import React from "react";

export function BuiltViewer(props: {
  /** Changes when another example is shown: the camera frames it and every part is shown again. */
  modelKey: string;
  meshPayload: SerializedMeshPayload;
  background: string;
  cameraPosition: [number, number, number];
  fov: number;
  xray: boolean;
  meshPosition: [number, number, number];
  meshRotation: [number, number, number];
}): React.ReactElement {
  const [hidden, setHidden] = React.useState<ReadonlySet<string>>(new Set());
  React.useEffect(() => setHidden(new Set()), [props.modelKey]);
  const toggle = (nodeId: string): void =>
    setHidden((previous) => {
      const next = new Set(previous);
      if (!next.delete(nodeId)) next.add(nodeId);
      return next;
    });

  return (
    <div style={{ position: "absolute", inset: 0 }}>
      {/* Millimetres: the default far plane (1000) would cut a bed frame. */}
      <Canvas camera={{ position: props.cameraPosition, fov: props.fov, near: 1, far: 50000 }}>
        <color attach="background" args={[props.background]} />
        <ambientLight intensity={0.9} />
        <hemisphereLight intensity={0.35} color="#ffffff" groundColor="#b9b29f" />
        <directionalLight intensity={1.0} position={[300, 500, 400]} />
        <Bounds key={props.modelKey} fit margin={1.3}>
          <MeshGroup
            meshPayload={props.meshPayload}
            position={props.meshPosition}
            rotation={props.meshRotation}
            hidden={hidden}
            xray={props.xray}
          />
        </Bounds>
        <OrbitControls makeDefault />
      </Canvas>
      <CadbuildrPartsTree
        partInstances={props.meshPayload.partInstances}
        hidden={hidden}
        onToggle={toggle}
        title="Parts"
        style={{ position: "absolute", top: 12, right: 12, maxHeight: "calc(100% - 24px)", overflow: "auto" }}
      />
    </div>
  );
}
