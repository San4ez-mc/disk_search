// StructureManager.gs — Drive folder tree and template management

/**
 * Builds a JSON tree of the Drive folder structure.
 * @param {string} folderId — Root folder ID
 * @returns {Object} folder tree as JSON
 */
function getDriveFolderTree(folderId) {
  var rootFolder = DriveApp.getFolderById(folderId);
  return _buildTree(rootFolder);
}

function _buildTree(folder) {
  var node = {
    name: folder.getName(),
    id: folder.getId(),
    children: [],
    files: [],
  };

  var subFolders = folder.getFolders();
  while (subFolders.hasNext()) {
    node.children.push(_buildTree(subFolders.next()));
  }

  var files = folder.getFiles();
  while (files.hasNext()) {
    var f = files.next();
    node.files.push({ name: f.getName(), id: f.getId(), mimeType: f.getMimeType() });
  }

  return node;
}

/**
 * Sends the Drive tree to the backend and caches it (1 hour TTL).
 * @param {string} folderId — Root folder ID
 */
function syncDriveTreeToBackend(folderId) {
  var tree = getDriveFolderTree(folderId);
  var result = apiPost("/api/structure/drive-tree", { tree: tree });
  return result;
}

/**
 * Gets the folder template from the backend.
 */
function getFolderTemplate() {
  return apiGet("/api/structure/template");
}

/**
 * Saves the folder template to the backend.
 * @param {Object} templateJson — template JSON
 */
function saveFolderTemplate(templateJson) {
  return apiPost("/api/structure/template", { template_json: templateJson });
}

/**
 * Counts files that don't match the template structure.
 * @param {string} folderId
 * @param {Object} template
 */
function countMismatchedFiles(folderId, template) {
  var allFiles = listFilesInFolder(folderId);
  var templatePaths = _extractTemplatePaths(template);
  var mismatched = 0;

  for (var i = 0; i < allFiles.length; i++) {
    var filePath = allFiles[i].folderPath;
    var matched = templatePaths.some(function(p) {
      return filePath.indexOf(p) === 0;
    });
    if (!matched) mismatched++;
  }

  return { total: allFiles.length, mismatched: mismatched };
}

function _extractTemplatePaths(node, prefix, paths) {
  prefix = prefix || "";
  paths = paths || [];
  var currentPath = prefix ? prefix + "/" + node.name : node.name;
  paths.push(currentPath);
  if (node.children) {
    node.children.forEach(function(child) {
      _extractTemplatePaths(child, currentPath, paths);
    });
  }
  return paths;
}
