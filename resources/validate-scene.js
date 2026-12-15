// Optional in-memory check inside a running Foundry client. No database writes.
(() => {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = ".json";
  input.onchange = async () => {
    try {
      const file = input.files?.[0];
      if (!file) return;
      const data = JSON.parse(await file.text());
      const target = data.flags?.["fvtt-map-forge"]?.targetFoundry;
      const current = Number(game.release.generation);
      if (current !== target) throw new Error(`Export targets Foundry ${target}; this client is ${current}. Re-export for this version.`);
      const draft = new CONFIG.Scene.documentClass(data, { strict: true });
      draft.validate({ strict: true });
      const exported = draft.toObject();
      for (const original of data.walls) {
        const wall = exported.walls.find(w => w._id === original._id);
        if (!wall || wall.c.some((n, i) => Math.abs(n - original.c[i]) > 0.01)) {
          throw new Error(`Wall coordinates changed during validation: ${original._id}`);
        }
        if (wall.door !== original.door || wall.ds !== original.ds) throw new Error("Door mapping changed");
      }
      if (exported.grid.size !== data.grid.size) throw new Error("Grid size was changed by Foundry validation");
      const dims = draft.getDimensions();
      console.log("Map Forge in-memory validation passed", { draft, dimensions: dims, source: data });
      ui.notifications.info("Map Forge: Scene and wall validation passed. No world documents were created.");
    } catch (error) {
      console.error("Map Forge validation failed", error);
      ui.notifications.error(`Map Forge: ${error.message}`);
    }
  };
  input.click();
})();
