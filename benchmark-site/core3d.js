/**
 * T-Zero 3D Core ("Gürültüden İmzaya")
 * Procedural nested T-1 → T-4 AST layers:
 *   - Outer shell: instanced code-token particles
 *   - Inner core: polished metal + frosted glass AST nodes
 *   - Lighting: PMREM studio environment + ACESFilmicToneMapping + sRGB output
 *   - Performance: DPR <= 2, paused when tab hidden, reduced particles on low-power devices,
 *     graceful no-op when WebGL is unavailable or prefers-reduced-motion is set.
 */
(function initTZeroCore3D() {
  const prefersReduced =
    typeof window !== "undefined" &&
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function boot() {
    const canvas = document.getElementById("hero-canvas");
    if (!canvas || typeof THREE === "undefined" || prefersReduced) {
      return;
    }

    const lowPower =
      (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) ||
      window.innerWidth < 768;
    const particleCount = lowPower ? 120 : 280;

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        alpha: true,
        antialias: !lowPower,
        powerPreference: "high-performance",
      });
    } catch (_) {
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    if (THREE.ACESFilmicToneMapping) {
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.1;
    }
    if (THREE.sRGBEncoding !== undefined) {
      renderer.outputEncoding = THREE.sRGBEncoding;
    }

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(
      40,
      window.innerWidth / Math.max(window.innerHeight, 1),
      0.1,
      100
    );
    camera.position.set(0, 0.25, 7.6);

    // PMREM procedural studio environment (offline, zero external HDR download delay)
    if (typeof THREE.PMREMGenerator === "function") {
      const pmrem = new THREE.PMREMGenerator(renderer);
      const envScene = new THREE.Scene();
      const box = new THREE.PlaneGeometry(14, 7);
      const topPanel = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: 0xf2f2f0 }));
      topPanel.position.set(5, 6, 4);
      topPanel.lookAt(0, 0, 0);
      envScene.add(topPanel);
      const sidePanel = new THREE.Mesh(box, new THREE.MeshBasicMaterial({ color: 0x6b6b6b }));
      sidePanel.position.set(-7, -2, -5);
      sidePanel.lookAt(0, 0, 0);
      envScene.add(sidePanel);
      scene.environment = pmrem.fromScene(envScene, 0.04).texture;
      pmrem.dispose();
    }

    // Monochrome studio lights
    scene.add(new THREE.AmbientLight(0xf2f2f0, 0.3));
    const key = new THREE.DirectionalLight(0xf2f2f0, 1.3);
    key.position.set(5, 7, 5);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0xb8b8b8, 0.8);
    rim.position.set(-6, -3, -4);
    scene.add(rim);

    const root = new THREE.Group();
    scene.add(root);

    // T-4: Inner polished metal AST core
    const t4 = new THREE.Mesh(
      new THREE.OctahedronGeometry(0.95, 1),
      new THREE.MeshStandardMaterial({
        color: 0xf2f2f0,
        metalness: 0.94,
        roughness: 0.14,
        flatShading: true,
      })
    );
    root.add(t4);

    // T-3: Frosted glass containment shell
    const t3 = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.55, 1),
      new THREE.MeshStandardMaterial({
        color: 0xb8b8b8,
        metalness: 0.15,
        roughness: 0.38,
        transparent: true,
        opacity: 0.22,
        wireframe: false,
      })
    );
    root.add(t3);

    // T-2: Structural AST wireframe ring
    const t2 = new THREE.Mesh(
      new THREE.TorusGeometry(2.2, 0.016, 12, 128),
      new THREE.MeshStandardMaterial({ color: 0xb8b8b8, metalness: 0.88, roughness: 0.24 })
    );
    t2.rotation.x = Math.PI * 0.4;
    root.add(t2);

    // T-1: Outer instanced code-token particles (scatter -> compress on scroll)
    const instGeo = new THREE.BoxGeometry(0.06, 0.018, 0.018);
    const instMat = new THREE.MeshStandardMaterial({
      color: 0xf2f2f0,
      metalness: 0.6,
      roughness: 0.35,
    });
    const inst = new THREE.InstancedMesh(instGeo, instMat, particleCount);
    const baseDirs = [];
    const baseRadii = [];
    const dummy = new THREE.Object3D();

    for (let i = 0; i < particleCount; i++) {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / particleCount);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      baseDirs.push(new THREE.Vector3(Math.sin(phi) * Math.cos(theta), Math.cos(phi), Math.sin(phi) * Math.sin(theta)));
      baseRadii.push(2.65 + (i % 7) * 0.28);
    }
    root.add(inst);

    let targetX = 0;
    let targetY = 0;
    let curX = 0;
    let curY = 0;
    let paused = false;

    window.addEventListener(
      "pointermove",
      (e) => {
        targetX = (e.clientX / Math.max(window.innerWidth, 1) - 0.5) * 0.6;
        targetY = (e.clientY / Math.max(window.innerHeight, 1) - 0.5) * 0.4;
      },
      { passive: true }
    );

    document.addEventListener("visibilitychange", () => {
      paused = document.hidden;
    });

    window.addEventListener("resize", () => {
      camera.aspect = window.innerWidth / Math.max(window.innerHeight, 1);
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    });

    function tick() {
      window.requestAnimationFrame(tick);
      if (paused) return;

      const s = Math.min((window.scrollY || 0) / Math.max(document.body.scrollHeight, 1), 1);
      curX += (targetX - curX) * 0.05;
      curY += (targetY - curY) * 0.05;

      // Scatter -> compress -> separate layers along scroll
      const compress = 1 - Math.min(s * 1.4, 0.58);
      for (let i = 0; i < particleCount; i++) {
        const d = baseDirs[i];
        const r = baseRadii[i] * compress;
        dummy.position.set(d.x * r, d.y * r, d.z * r);
        dummy.lookAt(0, 0, 0);
        dummy.updateMatrix();
        inst.setMatrixAt(i, dummy.matrix);
      }
      inst.instanceMatrix.needsUpdate = true;

      t4.rotation.y += 0.004;
      t3.rotation.y -= 0.0022;
      t3.scale.setScalar(1 + s * 0.32);
      t2.rotation.z += 0.0018;
      root.rotation.y = curX * 0.9 + s * Math.PI * 0.85;
      root.rotation.x = curY * 0.7;
      root.position.y = 0.2 - s * 1.1;

      renderer.render(scene, camera);
    }

    tick();
  }

  // Lazy start so hero text paints immediately (LCP unaffected)
  if ("requestIdleCallback" in window) {
    window.requestIdleCallback(boot, { timeout: 1200 });
  } else {
    window.addEventListener("load", () => setTimeout(boot, 120));
  }
})();
