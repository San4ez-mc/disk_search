// DriveReader.gs — Reads files from Google Drive

/**
 * Lists all files recursively in a given folder.
 * @param {string} folderId — Root folder ID to scan
 * @returns {Array} list of file metadata objects
 */
function listFilesInFolder(folderId) {
  var files = [];
  _scanFolder(DriveApp.getFolderById(folderId), "", files);
  return files;
}

function _scanFolder(folder, path, results) {
  var folderPath = path ? path + "/" + folder.getName() : folder.getName();

  // List files in this folder
  var fileIterator = folder.getFiles();
  while (fileIterator.hasNext()) {
    var file = fileIterator.next();
    results.push({
      id: file.getId(),
      name: file.getName(),
      mimeType: file.getMimeType(),
      folderPath: folderPath,
      modifiedAt: file.getLastUpdated().toISOString(),
    });
  }

  // Recurse into subfolders
  var subFolderIterator = folder.getFolders();
  while (subFolderIterator.hasNext()) {
    var subFolder = subFolderIterator.next();
    _scanFolder(subFolder, folderPath, results);
  }
}

/**
 * Exports a Google Doc or Sheet as plain text.
 * @param {string} fileId
 * @param {string} mimeType
 * @returns {string} plain text content
 */
function exportFileAsText(fileId, mimeType) {
  try {
    if (mimeType === "application/vnd.google-apps.document") {
      return DocumentApp.openById(fileId).getBody().getText();
    }
    if (mimeType === "application/vnd.google-apps.spreadsheet") {
      var ss = SpreadsheetApp.openById(fileId);
      var sheet = ss.getActiveSheet();
      var data = sheet.getDataRange().getValues();
      var lines = data.map(function(row) { return row.join("\t"); });
      return lines.slice(0, 501).join("\n"); // headers + 500 rows
    }
    // For other types — use Drive export
    var url = "https://www.googleapis.com/drive/v3/files/" + fileId + "/export?mimeType=text/plain";
    var response = UrlFetchApp.fetch(url, {
      headers: { Authorization: "Bearer " + ScriptApp.getOAuthToken() },
      muteHttpExceptions: true,
    });
    if (response.getResponseCode() === 200) {
      return response.getContentText();
    }
    return "";
  } catch (e) {
    Logger.log("Error exporting file " + fileId + ": " + e.message);
    return "";
  }
}
