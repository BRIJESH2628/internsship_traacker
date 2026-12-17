// Read the saved theme name from browser storage (defaults to "playful")
function getSavedTheme() {
  try {
    var savedTheme = localStorage.getItem("tracker_theme");
    if (savedTheme === "classic" || savedTheme === "playful") {
      return savedTheme;
    }
  } catch (error) {
    // If localStorage is blocked, use the default theme
  }
  return "playful";
}

// Save the chosen theme name to browser storage
function saveTheme(themeName) {
  try {
    localStorage.setItem("tracker_theme", themeName);
  } catch (error) {
    // Ignore storage errors so the switch still works for this visit
  }
}

// Apply the chosen stylesheet and update the switch button text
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
    } else {
      toggleButton.textContent = "Classic";
    }
  }
}

// Apply the saved theme right away in <head> before the page body is drawn
var currentTheme = getSavedTheme();
applyTheme(currentTheme);

// Once the header button exists, connect its click event and label
document.addEventListener("DOMContentLoaded", function () {
  applyTheme(currentTheme);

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
});
