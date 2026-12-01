// The 3D view: the source, the remesh, or the remesh's edges over the source.
// Z is up, the model turns about it. Drawn when something changes only.

import * as THREE from "../three/three.module.min.js";
import { OrbitControls } from "../three/OrbitControls.js";

const COLOURS = { ground: 0x3d3d3d, grid: 0x545454, x: 0xff3352, y: 0x8bdc00, source: 0xa9a9a9, remesh: 0xbfcbd6, edge: 0x15181c, under: 0x6b6b6b, over: 0x2dd4c4, pole: 0xff7a45 };
const TURN = 6; // seconds for a whole turn

/** The view in `stage`. Throws where there is no WebGL. */
export function createView(stage) {
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  stage.append(canvas);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(COLOURS.ground);
  const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 100);
  camera.up.set(0, 0, 1);
  scene.add(camera, new THREE.HemisphereLight(0xffffff, 0x59626e, 1.5));
  const light = new THREE.DirectionalLight(0xffffff, 1.8);
  light.position.set(-1, 2, 1);
  camera.add(light);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = false;

  // The file stands in `tilt` (its own up axis made Z), which turns in `spin`.
  const spin = new THREE.Group();
  const tilt = new THREE.Group();
  spin.add(tilt);
  scene.add(spin);
  const floor = new THREE.Group();
  scene.add(floor);

  const surface = (color) => new THREE.MeshStandardMaterial({
    color, flatShading: true, roughness: 0.8, metalness: 0, side: THREE.DoubleSide,
    polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  });
  // Drawn at its place but nearer by a hundredth, so that the edges of the
  // remesh, chords of the source, are not lost under it.
  const nearer = (material) => {
    material.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader.replace("#include <project_vertex>", "#include <project_vertex>\nmvPosition.xyz *= 0.99;\ngl_Position = projectionMatrix * mvPosition;");
    };
    return material;
  };
  const materials = {
    source: surface(COLOURS.source),
    remesh: surface(COLOURS.remesh),
    edge: new THREE.LineBasicMaterial({ color: COLOURS.edge }),
    faint: new THREE.LineBasicMaterial({ color: COLOURS.edge, transparent: true, opacity: 0.35 }),
    under: new THREE.LineBasicMaterial({ color: COLOURS.under }),
    over: nearer(new THREE.LineBasicMaterial({ color: COLOURS.over })),
    pole: nearer(new THREE.PointsMaterial({ color: COLOURS.pole, size: 7 * renderer.getPixelRatio(), sizeAttenuation: false })),
  };

  const shown = { source: null, remesh: null };
  let mode = "source";
  let wires = true;
  let zUp = false;
  let radius = 1;

  let asked = 0;
  let before = 0;
  let turning = false;
  const draw = () => {
    asked ||= requestAnimationFrame((now) => {
      asked = 0;
      if (turning) {
        spin.rotation.z = (spin.rotation.z + (2 * Math.PI * Math.min(now - before, 100)) / 1000 / TURN) % (2 * Math.PI);
        before = now;
        draw();
      }
      renderer.render(scene, camera);
    });
  };
  controls.addEventListener("change", draw);

  function apply() {
    const { source, remesh } = shown;
    if (source) {
      source.mesh.visible = mode !== "remesh";
      source.lines.visible = wires && mode !== "remesh";
      // Grey, under the edges of the remesh.
      source.lines.material = mode === "both" ? materials.under : materials.faint;
    }
    if (remesh) {
      remesh.mesh.visible = mode === "remesh";
      remesh.lines.visible = mode === "both" || (wires && mode === "remesh");
      remesh.lines.material = mode === "both" ? materials.over : materials.edge;
      remesh.points.visible = mode !== "source";
    }
    draw();
  }

  function clear(name) {
    if (!shown[name]) return;
    for (const object of Object.values(shown[name])) {
      tilt.remove(object);
      object.geometry.dispose();
    }
    shown[name] = null;
  }

  /** Shows `view` (`drawn` in model.js) as the source or the remesh, or nothing. */
  function set(name, view) {
    clear(name);
    if (view) {
      const position = new THREE.BufferAttribute(view.positions, 3);
      const indexed = (index) => new THREE.BufferGeometry().setAttribute("position", position).setIndex(new THREE.BufferAttribute(index, 1));
      shown[name] = {
        mesh: new THREE.Mesh(indexed(view.triangles), materials[name]),
        lines: new THREE.LineSegments(indexed(view.edges), materials.faint),
        points: new THREE.Points(indexed(view.poles), materials.pole),
      };
      // A source has no poles to speak of: every vertex of triangles is one.
      shown[name].points.visible = false;
      tilt.add(...Object.values(shown[name]));
      if (name === "source") {
        stand(view.size);
        frame();
      }
    }
    apply();
  }

  let size = [1, 1, 1];
  /** Sets the model upright and the floor under it. */
  function stand(of = size) {
    size = of;
    tilt.rotation.x = zUp ? 0 : Math.PI / 2;
    radius = Math.hypot(...size) / 2 || 1;
    for (const object of [...floor.children]) {
      floor.remove(object);
      object.geometry.dispose();
      object.material.dispose();
    }
    const step = 10 ** Math.floor(Math.log10(radius));
    const half = 10 * step;
    const z = -(zUp ? size[2] : size[1]) / 2;
    const line = (points, color, opacity) => {
      const geometry = new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
      floor.add(new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ color, transparent: true, opacity })));
    };
    const lines = [];
    for (let k = -10; k <= 10; k++) if (k) lines.push(k * step, -half, z, k * step, half, z, -half, k * step, z, half, k * step, z);
    line(lines, COLOURS.grid, 0.7);
    line([-half, 0, z, half, 0, z], COLOURS.x, 0.6);
    line([0, -half, z, 0, half, z], COLOURS.y, 0.6);
    draw();
  }

  /** Looks at the whole model, from where the camera is or from `direction`. */
  function frame(direction = [0.62, -0.72, 0.36]) {
    const aspect = Math.min(1, camera.aspect);
    const distance = (radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) / aspect) * 1.05;
    camera.near = distance / 1000;
    camera.far = distance * 100;
    controls.target.set(0, 0, 0);
    camera.position.set(...direction).normalize().multiplyScalar(distance);
    camera.updateProjectionMatrix();
    controls.update();
    draw();
  }

  new ResizeObserver(() => {
    const { clientWidth: width, clientHeight: height } = stage;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    draw();
  }).observe(stage);
  stand();
  frame();

  return {
    canvas,
    set,
    frame,
    get turning() { return turning; },
    get angle() { return spin.rotation.z; },
    show(name) { mode = name; apply(); },
    wires(on) { wires = on; apply(); },
    up(axis) { zUp = axis === "z"; stand(); },
    turn(on) { turning = on; before = performance.now(); draw(); },
    /** Turned back to where it was read. */
    reset() { spin.rotation.z = 0; frame(); },
  };
}
