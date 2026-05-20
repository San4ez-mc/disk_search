function getFolderTree(folderId) {
  return { folderId: folderId, nodes: [] };
}

function compareToTemplate(tree, template) {
  return { tree: tree, template: template, mismatches: [] };
}
