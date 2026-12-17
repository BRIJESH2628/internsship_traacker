var STATUSES = ["Applied", "Interview", "Offer", "Rejected"];
var MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
var DAY = 24 * 60 * 60 * 1000;
var AVATAR_CLASSES = ["c-Applied", "c-Interview", "c-Offer", "c-Rejected"];
var SQUIGGLE = '<svg width="44" height="10" viewBox="0 0 44 10" fill="none"><path d="M2 6 Q7 0 12 6 T22 6 T32 6 T42 6" stroke="#0F1B2D" stroke-width="2" stroke-linecap="round"/></svg>';

var applicationList = [];
var editingApplicationId = null;
var pendingDeleteId = null;
var showOnlyDueFollowUps = false;
var hasLoadedOnce = false;
var hasAnimatedCounts = false;
var flashedApplicationId = null;
var flashedStatus = "";
var toastTimeoutId = null;

// Check if the user has turned on reduced motion in their device settings
function prefersReducedMotion() {
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return true;
  }
  return false;
}

// Smoothly count a number up from 0 to targetNumber over about 0.6 seconds
function animateCountUp(element, targetNumber) {
  if (targetNumber <= 0 || prefersReducedMotion()) {
    element.textContent = targetNumber;
    return;
  }
  var totalSteps = 20;
  var stepDelayMs = 30;
  var currentStep = 0;
  element.textContent = 0;

  var intervalId = setInterval(function () {
    currentStep = currentStep + 1;
    var nextValue = Math.round((currentStep / totalSteps) * targetNumber);
    element.textContent = nextValue;
    if (currentStep >= totalSteps) {
      element.textContent = targetNumber;
      clearInterval(intervalId);
    }
  }, stepDelayMs);
}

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
  var durationMs = isError ? 3500 : 2500;
  toastTimeoutId = setTimeout(function () {
    toastElement.classList.remove("visible");
    toastTimeoutId = null;
  }, durationMs);
}

// Update the live character counter under the Notes textarea
function updateNotesCharCount() {
  var notesField = document.getElementById("notes");
  var counter = document.getElementById("notesCharCount");
  if (notesField && counter) {
    counter.textContent = notesField.value.length + " / 1000 characters";
  }
}

// Hide the form error message box
function clearFormError() {
  var box = document.getElementById("formError");
  box.textContent = "";
  box.style.display = "none";
}

// Show a clear error message inside the form box
function showFormError(message) {
  var box = document.getElementById("formError");
  box.textContent = message;
  box.style.display = "block";
}

// Get today's local date as YYYY-MM-DD so it matches the date input format
function getTodayDateString() {
  var today = new Date();
  var year = String(today.getFullYear());
  var month = String(today.getMonth() + 1);
  if (month.length < 2) {
    month = "0" + month;
  }
  var day = String(today.getDate());
  if (day.length < 2) {
    day = "0" + day;
  }
  return year + "-" + month + "-" + day;
}

// Format a Date object as a short readable label like "Dec 17"
function formatShortDate(dateObject) {
  return MONTH_NAMES[dateObject.getMonth()] + " " + dateObject.getDate();
}

// Show the loading text inside the table card while the first request is in flight
function showTableLoading() {
  document.getElementById("loadingMessage").style.display = "block";
  document.getElementById("loadErrorMessage").style.display = "none";
  document.getElementById("friendlyEmptyState").style.display = "none";
  document.getElementById("tableWrap").style.display = "none";
}

// Show a clear error box with a Retry button inside the table card
function showTableLoadError(errorMessage) {
  document.getElementById("loadingMessage").style.display = "none";
  document.getElementById("loadErrorText").textContent = "Could not load applications: " + errorMessage;
  document.getElementById("loadErrorMessage").style.display = "flex";
}

// Get all applications from the Flask server and redraw the page
function loadApplications() {
  if (!hasLoadedOnce) {
    showTableLoading();
  }

  fetch("/api/applications")
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not load applications.");
        }
        return responseData;
      });
    })
    .then(function (loadedList) {
      if (loadedList === null) {
        return;
      }
      hasLoadedOnce = true;
      document.getElementById("loadingMessage").style.display = "none";
      document.getElementById("loadErrorMessage").style.display = "none";
      applicationList = loadedList;
      renderAll();
    })
    .catch(function (error) {
      if (!hasLoadedOnce) {
        document.getElementById("summaryText").textContent = "Could not load your applications.";
        showTableLoadError(error.message);
      } else {
        showToast("Error loading applications: " + error.message, true);
      }
    });
}

// Count how many applications currently have a given status
function countByStatus(status) {
  var count = 0;
  for (var i = 0; i < applicationList.length; i++) {
    if (applicationList[i].status === status) {
      count = count + 1;
    }
  }
  return count;
}

// Return "overdue", "today", or "" for one application.
// Comparing YYYY-MM-DD strings works because year, month, and day are ordered largest-to-smallest with leading zeros.
function getFollowUpState(applicationItem) {
  var followUpDate = applicationItem.follow_up_date || "";
  if (followUpDate === "") {
    return "";
  }
  if (applicationItem.status !== "Applied" && applicationItem.status !== "Interview") {
    return "";
  }
  var todayString = getTodayDateString();
  if (followUpDate < todayString) {
    return "overdue";
  }
  if (followUpDate === todayString) {
    return "today";
  }
  return "";
}

// Count how many applications have a follow-up due today or overdue
function countFollowUpsDue() {
  var count = 0;
  for (var i = 0; i < applicationList.length; i++) {
    if (getFollowUpState(applicationList[i]) !== "") {
      count = count + 1;
    }
  }
  return count;
}

// Draw the heading summary, the three fact pills, the four stage cards, and the colored bar
function renderPipeline() {
  var total = applicationList.length;
  var replied = total - countByStatus("Applied");
  var rate = 0;
  if (total > 0) {
    rate = Math.round(replied / total * 100);
  }
  var dueCount = countFollowUpsDue();

  document.getElementById("summaryText").textContent =
    "You have sent " + total + (total === 1 ? " application" : " applications") + " and heard back from " + replied + ".";

  var facts = document.getElementById("facts");
  facts.innerHTML = "";

  var sentFact = document.createElement("span");
  sentFact.className = "fact";
  sentFact.textContent = total + " sent";
  facts.appendChild(sentFact);

  var rateFact = document.createElement("span");
  rateFact.className = "fact";
  rateFact.textContent = rate + "% got a reply";
  facts.appendChild(rateFact);

  // Make the follow-ups due pill clickable so users can jump straight to overdue/today rows
  var dueButton = document.createElement("button");
  dueButton.type = "button";
  dueButton.className = "fact fact-btn";
  if (dueCount > 0) {
    dueButton.className = dueButton.className + " alert";
  }
  if (showOnlyDueFollowUps) {
    dueButton.className = dueButton.className + " fact-active";
    dueButton.setAttribute("aria-pressed", "true");
  } else {
    dueButton.setAttribute("aria-pressed", "false");
  }
  dueButton.textContent = dueCount + (dueCount === 1 ? " follow-up due" : " follow-ups due");
  dueButton.title = "Click to filter to overdue and due-today applications";
  dueButton.onclick = function () {
    showOnlyDueFollowUps = !showOnlyDueFollowUps;
    if (showOnlyDueFollowUps) {
      document.getElementById("filterStatus").value = "All";
    }
    renderPipeline();
    renderTable();
  };
  facts.appendChild(dueButton);

  var arches = document.getElementById("arches");
  var bar = document.getElementById("bar");
  arches.innerHTML = "";
  bar.innerHTML = "";

  var currentFilter = document.getElementById("filterStatus").value;
  var shouldAnimateNow = !hasAnimatedCounts;
  hasAnimatedCounts = true;

  for (var i = 0; i < STATUSES.length; i++) {
    (function (status, count) {
      var arch = document.createElement("button");
      arch.type = "button";
      arch.className = "arch c-" + status;
      if (!showOnlyDueFollowUps && currentFilter === status) {
        arch.className = arch.className + " arch-selected";
        arch.setAttribute("aria-pressed", "true");
      } else {
        arch.setAttribute("aria-pressed", "false");
      }
      arch.onclick = function () {
        var filterSelect = document.getElementById("filterStatus");
        showOnlyDueFollowUps = false;
        if (filterSelect.value === status) {
          filterSelect.value = "All";
        } else {
          filterSelect.value = status;
        }
        renderPipeline();
        renderTable();
      };

      var countEl = document.createElement("div");
      countEl.className = "count";
      if (shouldAnimateNow) {
        animateCountUp(countEl, count);
      } else {
        countEl.textContent = count;
      }

      var nameEl = document.createElement("div");
      nameEl.className = "name";
      nameEl.textContent = status;
      var squiggle = document.createElement("div");
      squiggle.innerHTML = SQUIGGLE; // fixed trusted drawing, not user text
      arch.appendChild(countEl);
      arch.appendChild(nameEl);
      arch.appendChild(squiggle);
      arches.appendChild(arch);

      if (count > 0) {
        var piece = document.createElement("div");
        piece.className = "c-" + status;
        piece.style.width = (count / total * 100) + "%";
        bar.appendChild(piece);
      }
    })(STATUSES[i], countByStatus(STATUSES[i]));
  }
}

// Draw the bar chart showing how many applications were sent in each of the last 8 weeks
function renderChart() {
  var chart = document.getElementById("chart");
  chart.innerHTML = "";
  var weeks = [0, 0, 0, 0, 0, 0, 0, 0];
  var nowDate = new Date();
  var todayMidnight = new Date(nowDate.getFullYear(), nowDate.getMonth(), nowDate.getDate()).getTime();

  for (var i = 0; i < applicationList.length; i++) {
    var applied = new Date(applicationList[i].date_applied + "T00:00:00").getTime();
    var daysAgo = Math.round((todayMidnight - applied) / DAY);
    var weekIndex = Math.floor(daysAgo / 7);
    if (weekIndex >= 0 && weekIndex < 8) {
      weeks[7 - weekIndex] = weeks[7 - weekIndex] + 1;
    }
  }

  var biggest = 1;
  for (var j = 0; j < weeks.length; j++) {
    if (weeks[j] > biggest) {
      biggest = weeks[j];
    }
  }

  for (var k = 0; k < weeks.length; k++) {
    var weeksBack = 7 - k;
    var rangeEnd = new Date(todayMidnight - weeksBack * 7 * DAY);
    var rangeStart = new Date(todayMidnight - (weeksBack * 7 + 6) * DAY);
    var countWord = weeks[k] === 1 ? " application" : " applications";

    var col = document.createElement("div");
    col.className = "col";
    col.title = formatShortDate(rangeStart) + " – " + formatShortDate(rangeEnd) + ": " + weeks[k] + countWord;

    var num = document.createElement("div");
    num.className = "col-num";
    if (weeks[k] > 0) {
      num.textContent = weeks[k];
    }
    var barEl = document.createElement("div");
    barEl.className = "col-bar";
    if (weeks[k] === 0) {
      barEl.className = "col-bar zero";
    } else {
      barEl.style.height = (weeks[k] / biggest * 76) + "px";
    }
    col.appendChild(num);
    col.appendChild(barEl);
    chart.appendChild(col);
  }
}

// Check if an application matches the current search text, status filter, and due-only toggle
function matchesFilters(applicationItem) {
  var searchText = document.getElementById("search").value.toLowerCase().trim();
  var statusFilter = document.getElementById("filterStatus").value;
  var notesText = applicationItem.notes || "";
  var textToSearch = (applicationItem.company + " " + applicationItem.role + " " + notesText).toLowerCase();

  if (searchText !== "" && textToSearch.indexOf(searchText) === -1) {
    return false;
  }
  if (statusFilter !== "All" && applicationItem.status !== statusFilter) {
    return false;
  }
  if (showOnlyDueFollowUps && getFollowUpState(applicationItem) === "") {
    return false;
  }
  return true;
}

// Reset search text, status filter, and due-only filter back to showing everything
function clearAllFilters() {
  pendingDeleteId = null;
  document.getElementById("search").value = "";
  document.getElementById("filterStatus").value = "All";
  showOnlyDueFollowUps = false;
  renderPipeline();
  renderTable();
}

// Send a request to update the status of one application, then reload from the server
function changeStatus(applicationId, newStatus) {
  var requestOptions = {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: newStatus })
  };

  fetch("/api/applications/" + applicationId, requestOptions)
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not update status.");
        }
        return responseData;
      });
    })
    .then(function (result) {
      if (result === null) {
        return;
      }
      flashedApplicationId = applicationId;
      flashedStatus = newStatus;
      loadApplications();
    })
    .catch(function (error) {
      showToast("Error updating status: " + error.message, true);
      loadApplications();
    });
}

// Delete one application on the server (called after inline confirmation) and reload the list
function deleteApplication(applicationId) {
  var requestOptions = {
    method: "DELETE"
  };

  fetch("/api/applications/" + applicationId, requestOptions)
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not delete application.");
        }
        return responseData;
      });
    })
    .then(function (result) {
      if (result === null) {
        return;
      }
      pendingDeleteId = null;
      if (editingApplicationId === applicationId) {
        resetForm();
      }
      showToast("Application deleted", false);
      loadApplications();
    })
    .catch(function (error) {
      pendingDeleteId = null;
      renderTable();
      showToast("Error deleting application: " + error.message, true);
    });
}

// Check that a job link starts with http:// or https:// before using it as a clickable link
function isSafeLink(linkText) {
  var lowerLink = linkText.toLowerCase();
  return lowerLink.indexOf("http://") === 0 || lowerLink.indexOf("https://") === 0;
}

// Pick a color class for a company avatar based on its name (same name = same color)
function getAvatarClass(companyName) {
  var sum = 0;
  for (var i = 0; i < companyName.length; i++) {
    sum = sum + companyName.charCodeAt(i);
  }
  return AVATAR_CLASSES[sum % AVATAR_CLASSES.length];
}

// Sort a copy of the application list using the selected sort option
function sortApplications(items) {
  var sortOrder = document.getElementById("sortOrder").value;
  var sortedList = items.slice();

  sortedList.sort(function (a, b) {
    if (sortOrder === "oldest") {
      if (a.date_applied < b.date_applied) { return -1; }
      if (a.date_applied > b.date_applied) { return 1; }
      return 0;
    }
    if (sortOrder === "company") {
      var nameA = a.company.toLowerCase();
      var nameB = b.company.toLowerCase();
      if (nameA < nameB) { return -1; }
      if (nameA > nameB) { return 1; }
      return 0;
    }
    if (sortOrder === "followup") {
      var followA = a.follow_up_date || "9999-99-99";
      var followB = b.follow_up_date || "9999-99-99";
      if (followA < followB) { return -1; }
      if (followA > followB) { return 1; }
      return 0;
    }
    // Default: newest date applied first
    if (a.date_applied < b.date_applied) { return 1; }
    if (a.date_applied > b.date_applied) { return -1; }
    return 0;
  });

  return sortedList;
}

// Create one table row element for a single application
function buildRow(applicationItem) {
  var row = document.createElement("tr");
  if (flashedApplicationId === applicationItem.id && flashedStatus !== "") {
    row.className = "row-flash-" + flashedStatus;
  }

  // Company: colored circle + name (a link when the job link is valid)
  var companyCell = document.createElement("td");
  var who = document.createElement("div");
  who.className = "who";
  var avatar = document.createElement("div");
  avatar.className = "avatar " + getAvatarClass(applicationItem.company);
  avatar.textContent = applicationItem.company.charAt(0).toUpperCase();
  who.appendChild(avatar);

  var jobLinkValue = applicationItem.job_link || "";
  if (jobLinkValue !== "" && isSafeLink(jobLinkValue)) {
    var anchor = document.createElement("a");
    anchor.href = jobLinkValue;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = applicationItem.company;
    who.appendChild(anchor);
  } else {
    var nameText = document.createElement("span");
    nameText.textContent = applicationItem.company;
    who.appendChild(nameText);
  }
  companyCell.appendChild(who);

  // Role + a short preview of the notes
  var roleCell = document.createElement("td");
  var roleText = document.createElement("div");
  roleText.textContent = applicationItem.role;
  roleCell.appendChild(roleText);
  var notesValue = applicationItem.notes || "";
  if (notesValue !== "") {
    var noteText = document.createElement("div");
    noteText.className = "note";
    noteText.textContent = notesValue.length > 60 ? notesValue.slice(0, 60) + "..." : notesValue;
    noteText.title = notesValue;
    roleCell.appendChild(noteText);
  }

  var dateCell = document.createElement("td");
  dateCell.className = "muted";
  dateCell.textContent = applicationItem.date_applied;

  // Follow-up date stacked cleanly above any Overdue or Today badge
  var followCell = document.createElement("td");
  var followUpValue = applicationItem.follow_up_date || "";
  if (followUpValue !== "") {
    var followWrap = document.createElement("div");
    followWrap.className = "followup-cell";
    var followDateText = document.createElement("span");
    followDateText.textContent = followUpValue;
    followWrap.appendChild(followDateText);

    var state = getFollowUpState(applicationItem);
    if (state !== "") {
      var badge = document.createElement("span");
      badge.className = "badge " + state;
      badge.textContent = state === "overdue" ? "Overdue" : "Today";
      followWrap.appendChild(badge);
    }
    followCell.appendChild(followWrap);
  } else {
    followCell.className = "muted";
    followCell.textContent = "-";
  }

  var statusCell = document.createElement("td");
  var select = document.createElement("select");
  select.className = "status-select s-" + applicationItem.status;
  select.setAttribute("aria-label", "Status for " + applicationItem.company);
  for (var i = 0; i < STATUSES.length; i++) {
    var option = document.createElement("option");
    option.textContent = STATUSES[i];
    if (STATUSES[i] === applicationItem.status) {
      option.selected = true;
    }
    select.appendChild(option);
  }
  select.onchange = function () {
    changeStatus(applicationItem.id, select.value);
  };
  statusCell.appendChild(select);

  var actionCell = document.createElement("td");
  var actions = document.createElement("div");
  actions.className = "actions";

  // Use inline confirmation instead of a browser confirm() popup
  if (pendingDeleteId === applicationItem.id) {
    var confirmButton = document.createElement("button");
    confirmButton.type = "button";
    confirmButton.className = "btn btn-small btn-confirm-delete";
    confirmButton.textContent = "Confirm";
    confirmButton.onclick = function () {
      deleteApplication(applicationItem.id);
    };

    var cancelDeleteButton = document.createElement("button");
    cancelDeleteButton.type = "button";
    cancelDeleteButton.className = "btn btn-small";
    cancelDeleteButton.textContent = "Cancel";
    cancelDeleteButton.onclick = function () {
      pendingDeleteId = null;
      renderTable();
    };

    actions.appendChild(confirmButton);
    actions.appendChild(cancelDeleteButton);
  } else {
    var editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "btn btn-small";
    editButton.textContent = "Edit";
    editButton.onclick = function () {
      pendingDeleteId = null;
      startEdit(applicationItem);
    };

    var deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "btn btn-small btn-danger";
    deleteButton.textContent = "Delete";
    deleteButton.onclick = function () {
      pendingDeleteId = applicationItem.id;
      renderTable();
    };

    actions.appendChild(editButton);
    actions.appendChild(deleteButton);
  }

  actionCell.appendChild(actions);

  row.appendChild(companyCell);
  row.appendChild(roleCell);
  row.appendChild(dateCell);
  row.appendChild(followCell);
  row.appendChild(statusCell);
  row.appendChild(actionCell);
  return row;
}

// Clear and rebuild the applications table using the active search, filter, and sort settings
function renderTable() {
  var friendlyEmpty = document.getElementById("friendlyEmptyState");
  var tableWrap = document.getElementById("tableWrap");
  var filtersBar = document.getElementById("filtersBar");

  if (applicationList.length === 0) {
    friendlyEmpty.style.display = "block";
    tableWrap.style.display = "none";
    filtersBar.style.display = "none";
    flashedApplicationId = null;
    flashedStatus = "";
    return;
  }

  friendlyEmpty.style.display = "none";
  tableWrap.style.display = "block";
  filtersBar.style.display = "flex";

  var body = document.getElementById("tableBody");
  body.innerHTML = "";
  var shown = 0;

  var sorted = sortApplications(applicationList);

  for (var i = 0; i < sorted.length; i++) {
    if (matchesFilters(sorted[i])) {
      body.appendChild(buildRow(sorted[i]));
      shown = shown + 1;
    }
  }
  document.getElementById("emptyMessage").style.display = shown === 0 ? "block" : "none";

  flashedApplicationId = null;
  flashedStatus = "";
}

// Redraw all parts of the page
function renderAll() {
  renderPipeline();
  renderChart();
  renderTable();
}

// Put the form back to "Add application" mode
function resetForm() {
  editingApplicationId = null;
  document.getElementById("addForm").reset();
  document.getElementById("date").value = getTodayDateString();
  document.getElementById("status").disabled = false;
  document.getElementById("statusEditHint").style.display = "none";
  document.getElementById("formTitle").textContent = "Add application";
  document.getElementById("submitButton").textContent = "Add application";
  document.getElementById("cancelButton").style.display = "none";
  clearFormError();
  updateNotesCharCount();
}

// Fill the form with one application so it can be edited and focus the company input
function startEdit(applicationItem) {
  editingApplicationId = applicationItem.id;
  var companyInput = document.getElementById("company");
  companyInput.value = applicationItem.company;
  document.getElementById("role").value = applicationItem.role;
  document.getElementById("date").value = applicationItem.date_applied;
  document.getElementById("followUp").value = applicationItem.follow_up_date || "";
  document.getElementById("status").value = applicationItem.status;
  document.getElementById("status").disabled = true;
  document.getElementById("statusEditHint").style.display = "block";
  document.getElementById("link").value = applicationItem.job_link || "";
  document.getElementById("notes").value = applicationItem.notes || "";
  document.getElementById("formTitle").textContent = "Edit application";
  document.getElementById("submitButton").textContent = "Save changes";
  document.getElementById("cancelButton").style.display = "inline-flex";
  clearFormError();
  updateNotesCharCount();
  document.getElementById("addForm").scrollIntoView({ behavior: "smooth", block: "center" });
  companyInput.focus();
}

// Handle submitting the form: either save edits to an existing row or add a new one
document.getElementById("addForm").onsubmit = function (event) {
  event.preventDefault();
  clearFormError();

  var jobLinkValue = document.getElementById("link").value.trim();
  if (jobLinkValue !== "" && !isSafeLink(jobLinkValue)) {
    showFormError("The job link must start with http:// or https://");
    return;
  }

  var companyValue = document.getElementById("company").value.trim();
  var roleValue = document.getElementById("role").value.trim();
  var dateValue = document.getElementById("date").value;
  var followUpValue = document.getElementById("followUp").value;
  var statusValue = document.getElementById("status").value;
  var notesValue = document.getElementById("notes").value.trim();

  var targetUrl = "/api/applications";
  var requestMethod = "POST";
  var payload = {
    company: companyValue,
    role: roleValue,
    date: dateValue,
    follow_up_date: followUpValue,
    status: statusValue,
    job_link: jobLinkValue,
    notes: notesValue
  };

  if (editingApplicationId !== null) {
    targetUrl = "/api/applications/" + editingApplicationId + "/details";
    requestMethod = "PUT";
    payload = {
      company: companyValue,
      role: roleValue,
      date: dateValue,
      follow_up_date: followUpValue,
      job_link: jobLinkValue,
      notes: notesValue
    };
  }

  var submitButton = document.getElementById("submitButton");
  submitButton.disabled = true;

  var requestOptions = {
    method: requestMethod,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  };

  fetch(targetUrl, requestOptions)
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not save application.");
        }
        return responseData;
      });
    })
    .then(function (result) {
      if (result === null) {
        return;
      }
      var wasEditing = editingApplicationId !== null;
      resetForm();
      if (wasEditing) {
        showToast("Changes saved", false);
      } else {
        showToast("Application added", false);
      }
      loadApplications();
    })
    .catch(function (error) {
      showFormError(error.message);
    })
    .finally(function () {
      submitButton.disabled = false;
    });
};

document.getElementById("addForm").oninput = function () {
  clearFormError();
};
document.getElementById("notes").oninput = function () {
  updateNotesCharCount();
  clearFormError();
};
document.getElementById("cancelButton").onclick = resetForm;
document.getElementById("emptyAddButton").onclick = function () {
  document.getElementById("company").focus();
};
document.getElementById("clearFiltersButton").onclick = clearAllFilters;
document.getElementById("retryLoadButton").onclick = loadApplications;
document.getElementById("remindersToggle").onclick = function () {
  fetch("/api/reminders/toggle", { method: "POST" })
    .then(function (response) {
      if (response.status === 401) {
        window.location.href = "/login";
        return null;
      }
      return response.json().then(function (responseData) {
        if (!response.ok) {
          throw new Error(responseData.error || "Could not update reminders.");
        }
        return responseData;
      });
    })
    .then(function (result) {
      if (result === null) {
        return;
      }
      var toggleButton = document.getElementById("remindersToggle");
      if (result.reminders_enabled) {
        toggleButton.textContent = "Reminders: On";
        showToast("Email reminders turned on", false);
      } else {
        toggleButton.textContent = "Reminders: Off";
        showToast("Email reminders turned off", false);
      }
    })
    .catch(function (error) {
      showToast("Error updating reminders: " + error.message, true);
    });
};
document.getElementById("search").oninput = function () {
  pendingDeleteId = null;
  renderTable();
};
document.getElementById("filterStatus").onchange = function () {
  pendingDeleteId = null;
  showOnlyDueFollowUps = false;
  renderPipeline();
  renderTable();
};
document.getElementById("sortOrder").onchange = function () {
  pendingDeleteId = null;
  renderTable();
};

// Allow pressing Escape to cancel an inline delete confirmation or exit edit mode
document.addEventListener("keydown", function (event) {
  if (event.key === "Escape") {
    if (pendingDeleteId !== null) {
      pendingDeleteId = null;
      renderTable();
    } else if (editingApplicationId !== null) {
      resetForm();
    }
  }
});

// Start: reset the form to today's date and load applications from the server
resetForm();
loadApplications();
