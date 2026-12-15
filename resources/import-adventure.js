// User-run Foundry macro. Creates new documents only, after review and confirmation.
(async () => {
  if (!game.user.isGM) return ui.notifications.error("GM access required.");
  const input = document.createElement("input");
  input.type = "file";
  input.accept = ".json";
  input.onchange = async () => {
    let journalsCreated = false;
    try {
      const file = input.files?.[0];
      if (!file) return;
      const data = JSON.parse(await file.text());
      if (data.format !== "fvtt-map-forge-adventure" || data.version !== 3) throw new Error("Not a Map Forge V3 adventure export.");
      if (Number(game.release.generation) !== data.targetFoundry) throw new Error("Foundry version differs from export target.");
      const JournalClass = CONFIG.JournalEntry.documentClass;
      const SceneClass = CONFIG.Scene.documentClass;
      const ids = new Set();
      for (const [rows, collection, Class] of [[data.journals, game.journal, JournalClass], [data.scenes, game.scenes, SceneClass]]) {
        for (const row of rows) {
          if (ids.has(row._id) || collection.has(row._id)) throw new Error(`ID collision: ${row.name}. No documents created.`);
          ids.add(row._id);
          const draft = new Class(row, {strict: true});
          draft.validate({strict: true});
        }
      }
      for (const scene of data.scenes) {
        for (const note of scene.notes ?? []) {
          const journal = data.journals.find(j => j._id === note.entryId);
          if (!journal?.pages.some(p => p._id === note.pageId)) throw new Error(`Broken Journal reference: ${note.text}`);
        }
      }
      const confirmed = await Dialog.confirm({title: "Import Map Forge Adventure", content: `<p>Create ${data.journals.length} Journals and ${data.scenes.length} Scenes?</p><p>Upload the assets first. Existing documents will not be replaced.</p>`});
      if (!confirmed) return;
      await JournalClass.createDocuments(data.journals, {keepId: true});
      journalsCreated = true;
      await SceneClass.createDocuments(data.scenes, {keepId: true});
      ui.notifications.info("Adventure imported. Verify map backgrounds and Journal pins.");
    } catch (error) {
      console.error("Map Forge adventure import", error);
      ui.notifications.error(`${error.message}${journalsCreated ? " Journals were already created; inspect the world before retrying." : ""}`, {permanent: true});
    }
  };
  input.click();
})();
