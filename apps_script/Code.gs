// Code.gs — Main controller: routing, OAuth, BASE_URL
// Deploy as Web App: Execute as "Me", Access "Anyone"

var BASE_URL = "https://yourdomain.ua"; // Replace with your backend URL
var WORKSPACE_TOKEN = ""; // Set via Settings UI

/**
 * Web App entry point — routes GET requests
 */
function doGet(e) {
  var page = e.parameter.page || "sidebar";
  if (page === "settings") {
    return HtmlService.createHtmlOutputFromFile("Settings")
      .setTitle("Drive AI — Settings")
      .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.DEFAULT);
  }
  return HtmlService.createHtmlOutputFromFile("Sidebar")
    .setTitle("Drive AI — Indexation")
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.DEFAULT);
}

/**
 * Returns the saved workspace token from Script Properties
 */
function getWorkspaceToken() {
  return PropertiesService.getScriptProperties().getProperty("WORKSPACE_TOKEN") || "";
}

/**
 * Saves workspace token
 */
function saveWorkspaceToken(token) {
  PropertiesService.getScriptProperties().setProperty("WORKSPACE_TOKEN", token);
  return { ok: true };
}

/**
 * Returns the BASE_URL
 */
function getBaseUrl() {
  return PropertiesService.getScriptProperties().getProperty("BASE_URL") || BASE_URL;
}

/**
 * Saves BASE_URL
 */
function saveBaseUrl(url) {
  PropertiesService.getScriptProperties().setProperty("BASE_URL", url);
  return { ok: true };
}

/**
 * Makes an authenticated POST request to the backend
 */
function apiPost(path, payload) {
  var token = getWorkspaceToken();
  var url = getBaseUrl() + path;
  var options = {
    method: "post",
    contentType: "application/json",
    headers: { Authorization: "Bearer " + token },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true,
  };
  var response = UrlFetchApp.fetch(url, options);
  return JSON.parse(response.getContentText());
}

/**
 * Makes an authenticated GET request to the backend
 */
function apiGet(path) {
  var token = getWorkspaceToken();
  var url = getBaseUrl() + path;
  var options = {
    method: "get",
    headers: { Authorization: "Bearer " + token },
    muteHttpExceptions: true,
  };
  var response = UrlFetchApp.fetch(url, options);
  return JSON.parse(response.getContentText());
}
