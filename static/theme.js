// Read the saved design style ("playful" or "classic") from browser storage
function getSavedTheme() {
  try {
    var savedTheme = localStorage.getItem("tracker_theme");
    if (savedTheme === "classic" || savedTheme === "playful") {
      return savedTheme;
    }
  } catch (error) {
    // If localStorage is blocked, use the default design
  }
  return "playful";
}

// Save the chosen design style ("playful" or "classic") to browser storage
function saveTheme(themeName) {
  try {
    localStorage.setItem("tracker_theme", themeName);
  } catch (error) {
    // Ignore storage errors so the switch still works for this visit
  }
}

// Read the saved color mode ("light" or "dark"), or use the computer's own setting on first visit
function getSavedColorMode() {
  try {
    var savedMode = localStorage.getItem("tracker_color_mode");
    if (savedMode === "dark" || savedMode === "light") {
      return savedMode;
    }
  } catch (error) {
    // Ignore storage errors and fall back to system preference
  }
  if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
    return "dark";
  }
  return "light";
}

// Save the chosen color mode ("light" or "dark") to browser storage
function saveColorMode(colorMode) {
  try {
    localStorage.setItem("tracker_color_mode", colorMode);
  } catch (error) {
    // Ignore storage errors so the toggle still works for this visit
  }
}

// Apply the chosen stylesheet and update the Playful/Classic button text
function applyTheme(themeName) {
  var themeLink = document.getElementById("theme-link");
  if (themeLink) {
    if (themeName === "classic") {
      themeLink.href = "/static/style-classic.css";
    } else {
      themeLink.href = "/static/style-playful.css";
    }
  }

  var toggleButton = document.getElementById("themeToggle");
  if (toggleButton) {
    if (themeName === "classic") {
      toggleButton.textContent = "Playful";
      toggleButton.setAttribute("aria-label", "Switch to Playful design");
    } else {
      toggleButton.textContent = "Classic";
      toggleButton.setAttribute("aria-label", "Switch to Classic design");
    }
  }
}

// Set the data-theme attribute on the <html> element and update the Dark/Light button text
function applyColorMode(colorMode) {
  document.documentElement.setAttribute("data-theme", colorMode);

  var darkModeButton = document.getElementById("darkModeToggle");
  if (darkModeButton) {
    if (colorMode === "dark") {
      darkModeButton.textContent = "Light";
      darkModeButton.setAttribute("aria-label", "Switch to light mode");
    } else {
      darkModeButton.textContent = "Dark";
      darkModeButton.setAttribute("aria-label", "Switch to dark mode");
    }
  }
}

// Apply both saved settings right away in <head> before the page body is drawn
var currentTheme = getSavedTheme();
var currentColorMode = getSavedColorMode();
applyTheme(currentTheme);
applyColorMode(currentColorMode);

// Once the header buttons exist, connect their click events and labels
document.addEventListener("DOMContentLoaded", function () {
  applyTheme(currentTheme);
  applyColorMode(currentColorMode);

  var toggleButton = document.getElementById("themeToggle");
  if (toggleButton) {
    toggleButton.onclick = function () {
      if (currentTheme === "playful") {
        currentTheme = "classic";
      } else {
        currentTheme = "playful";
      }
      saveTheme(currentTheme);
      applyTheme(currentTheme);
    };
  }

  var darkModeButton = document.getElementById("darkModeToggle");
  if (darkModeButton) {
    darkModeButton.onclick = function () {
      if (currentColorMode === "dark") {
        currentColorMode = "light";
      } else {
        currentColorMode = "dark";
      }
      saveColorMode(currentColorMode);
      applyColorMode(currentColorMode);
    };
  }
});
