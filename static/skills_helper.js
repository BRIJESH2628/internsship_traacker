var toastTimeoutId = null;

// Show a small confirmation or error message in the bottom right corner
function showToast(message, isError) {
  var toastElement = document.getElementById("toastMessage");
  if (!toastElement) {
    return;
  }
  toastElement.textContent = message;
  if (isError) {
    toastElement.classList.add("toast-error");
  } else {
    toastElement.classList.remove("toast-error");
  }
  toastElement.classList.add("visible");

  if (toastTimeoutId !== null) {
    clearTimeout(toastTimeoutId);
  }
  toastTimeoutId = setTimeout(function () {
    toastElement.classList.remove("visible");
    toastTimeoutId = null;
  }, 2200);
}

// Copy a resume bullet point to the clipboard and show a short confirmation
function copyResumePoint(pointText) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(pointText)
      .then(function () {
        showToast("Copied!", false);
      })
      .catch(function () {
        showToast("Could not copy text.", true);
      });
  } else {
    showToast("Copy is not supported in this browser.", true);
  }
}

// Update the live character counter under the job description textarea
function updateCharacterCount() {
  var textarea = document.getElementById("jobDescription");
  var counter = document.getElementById("charCount");
  counter.textContent = textarea.value.length + " / 6000 characters";
}

// Show a clear error message inside the form error box
function showAnalyzeError(message) {
  var errorBox = document.getElementById("analyzeError");
  errorBox.textContent = message;
  errorBox.style.display = "block";
}

// Hide the error box before sending a new request
function clearAnalyzeError() {
  var errorBox = document.getElementById("analyzeError");
  errorBox.textContent = "";
  errorBox.style.display = "none";
}

// Draw the key skills and resume points safely using textContent
function renderAnalysisResults(responseData) {
  var placeholder = document.getElementById("resultsPlaceholder");
  var resultsContent = document.getElementById("resultsContent");
  var skillsList = document.getElementById("keySkillsList");
  var pointsList = document.getElementById("resumePointsList");
  var remainingNote = document.getElementById("remainingNote");

  skillsList.innerHTML = "";
  pointsList.innerHTML = "";

  var keySkills = responseData.key_skills || [];
  for (var i = 0; i < keySkills.length; i++) {
    var skillItem = document.createElement("li");
    skillItem.className = "skill-tag";
    skillItem.textContent = keySkills[i];
    skillsList.appendChild(skillItem);
  }

  var resumePoints = responseData.resume_points || [];
  for (var j = 0; j < resumePoints.length; j++) {
    (function (pointText) {
      var pointItem = document.createElement("li");
      pointItem.className = "resume-item";

      var pointSpan = document.createElement("span");
      pointSpan.className = "resume-text";
      pointSpan.textContent = pointText;

      var copyButton = document.createElement("button");
      copyButton.type = "button";
      copyButton.className = "btn btn-small";
      copyButton.textContent = "Copy";
      copyButton.onclick = function () {
        copyResumePoint(pointText);
      };

      pointItem.appendChild(pointSpan);
      pointItem.appendChild(copyButton);
      pointsList.appendChild(pointItem);
    })(resumePoints[j]);
  }

  if (typeof responseData.remaining_today === "number") {
    remainingNote.textContent = "Analyses left today: " + responseData.remaining_today + " of 10";
  }

  placeholder.style.display = "none";
  resultsContent.style.display = "block";
}

// Send the pasted job description to POST /api/analyze when the form is submitted
document.getElementById("analyzeForm").onsubmit = function (event) {
  event.preventDefault();
  clearAnalyzeError();

  var jobDescriptionText = document.getElementById("jobDescription").value.trim();
  if (jobDescriptionText === "") {
    showAnalyzeError("Please paste a job description first.");
    return;
  }
  if (jobDescriptionText.length > 6000) {
    showAnalyzeError("Job description must be 6000 characters or fewer.");
    return;
  }

  var analyzeButton = document.getElementById("analyzeButton");
  analyzeButton.disabled = true;
  analyzeButton.textContent = "Analyzing...";

  var requestOptions = {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ job_description: jobDescriptionText })
  };

  fetch("/api/analyze", requestOptions)
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not analyze the job description.");
        }
        return responseData;
      });
    })
    .then(function (resultData) {
      if (resultData === null) {
        return;
      }
      renderAnalysisResults(resultData);
    })
    .catch(function (error) {
      showAnalyzeError(error.message);
    })
    .finally(function () {
      analyzeButton.disabled = false;
      analyzeButton.textContent = "Analyze";
    });
};

document.getElementById("jobDescription").oninput = function () {
  updateCharacterCount();
  clearAnalyzeError();
};
updateCharacterCount();
