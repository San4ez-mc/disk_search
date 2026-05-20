function startIndexing(folderId, privacyExclusions) {
  return { folderId: folderId, privacyExclusions: privacyExclusions || [] };
}

function sendBatchToBackend(files) {
  return files;
}
