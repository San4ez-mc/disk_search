// IndexManager.gs — Manages the indexation process with batching

var BATCH_SIZE = 10; // files per batch (Apps Script 6-min limit)
var DELAY_MS = 200;  // delay between API calls to respect Drive quota

/**
 * Starts indexation from the UI.
 * Called from Sidebar.html
 * @param {string} folderId — Google Drive folder ID to index
 * @returns {Object} job info
 */
function startIndexation(folderId) {
  // 1. Create indexing job on backend
  var jobResponse = apiPost("/api/index/start", {});
  var jobId = jobResponse.id;

  // 2. Save state for continuation
  var props = PropertiesService.getScriptProperties();
  props.setProperty("INDEX_JOB_ID", jobId);
  props.setProperty("INDEX_FOLDER_ID", folderId);
  props.setProperty("INDEX_OFFSET", "0");
  props.setProperty("INDEX_RUNNING", "true");

  // 3. Collect all files
  var allFiles = listFilesInFolder(folderId);
  props.setProperty("INDEX_ALL_FILES", JSON.stringify(allFiles));

  // 4. Process first batch
  _processBatch(allFiles, 0, jobId);

  return { jobId: jobId, totalFiles: allFiles.length };
}

/**
 * Processes a batch of files (called recursively or via trigger)
 */
function _processBatch(allFiles, offset, jobId) {
  var batch = allFiles.slice(offset, offset + BATCH_SIZE);
  if (batch.length === 0) {
    PropertiesService.getScriptProperties().setProperty("INDEX_RUNNING", "false");
    return;
  }

  var chunks = [];
  for (var i = 0; i < batch.length; i++) {
    var file = batch[i];
    // Skip non-indexable types
    var supportedTypes = [
      "application/vnd.google-apps.document",
      "application/vnd.google-apps.spreadsheet",
      "application/pdf",
      "text/plain",
      "text/markdown",
    ];
    if (supportedTypes.indexOf(file.mimeType) === -1) continue;

    var text = exportFileAsText(file.id, file.mimeType);
    if (!text || text.trim().length === 0) continue;

    chunks.push({
      drive_file_id: file.id,
      name: file.name,
      mime_type: file.mimeType,
      folder_path: file.folderPath,
      content: text,
    });

    Utilities.sleep(DELAY_MS);
  }

  if (chunks.length > 0) {
    apiPost("/api/index/chunks", { chunks: chunks, job_id: jobId });
  }

  var nextOffset = offset + BATCH_SIZE;
  PropertiesService.getScriptProperties().setProperty("INDEX_OFFSET", String(nextOffset));

  if (nextOffset < allFiles.length) {
    // Schedule continuation via time-based trigger
    _scheduleNextBatch();
  } else {
    PropertiesService.getScriptProperties().setProperty("INDEX_RUNNING", "false");
  }
}

/**
 * Creates a one-time trigger to continue indexation
 */
function _scheduleNextBatch() {
  ScriptApp.newTrigger("continueIndexation")
    .timeBased()
    .after(1000) // 1 second
    .create();
}

/**
 * Continuation function called by trigger
 */
function continueIndexation() {
  // Delete this trigger
  var triggers = ScriptApp.getProjectTriggers();
  for (var i = 0; i < triggers.length; i++) {
    if (triggers[i].getHandlerFunction() === "continueIndexation") {
      ScriptApp.deleteTrigger(triggers[i]);
    }
  }

  var props = PropertiesService.getScriptProperties();
  if (props.getProperty("INDEX_RUNNING") !== "true") return;

  var allFiles = JSON.parse(props.getProperty("INDEX_ALL_FILES") || "[]");
  var offset = parseInt(props.getProperty("INDEX_OFFSET") || "0", 10);
  var jobId = props.getProperty("INDEX_JOB_ID");

  _processBatch(allFiles, offset, jobId);
}

/**
 * Returns the current indexation status
 */
function getIndexStatus() {
  return apiGet("/api/index/status");
}

/**
 * Stops indexation
 */
function stopIndexation() {
  PropertiesService.getScriptProperties().setProperty("INDEX_RUNNING", "false");
  // Delete pending triggers
  var triggers = ScriptApp.getProjectTriggers();
  for (var i = 0; i < triggers.length; i++) {
    if (triggers[i].getHandlerFunction() === "continueIndexation") {
      ScriptApp.deleteTrigger(triggers[i]);
    }
  }
  return { ok: true };
}
