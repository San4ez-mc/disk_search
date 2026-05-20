function appendToDoc(docId, content) {
  return { docId: docId, content: content };
}

function createFileInFolder(folderId, fileName, content) {
  return { folderId: folderId, fileName: fileName, content: content };
}
