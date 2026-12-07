function initComparePage() {
  initLayout("compare", "Vehicle & Variant Comparison");

  const form = document.getElementById("compare-form");
  form.addEventListener("submit", handleCompare);
}

function applyPreset(vehicleA, vehicleB, type) {
  document.getElementById("vehicle-a").value = vehicleA;
  document.getElementById("vehicle-b").value = vehicleB;
  document.getElementById("comparison-type").value = type;
}

async function handleCompare(e) {
  e.preventDefault();
  hideAlert("compare-alert");

  const vehicleA = document.getElementById("vehicle-a").value.trim();
  const vehicleB = document.getElementById("vehicle-b").value.trim();
  const comparisonType = document.getElementById("comparison-type").value;
  const focusArea = document.getElementById("focus-area").value.trim();
  const btn = document.getElementById("compare-btn");
  const resultCard = document.getElementById("compare-result-card");
  const resultBody = document.getElementById("compare-result-body");

  if (!vehicleA || !vehicleB) {
    showAlert("compare-alert", "Please enter both vehicles or variants to compare.", "error");
    return;
  }

  btn.disabled = true;
  btn.textContent = "Comparing Brochures...";
  resultCard.style.display = "block";
  resultBody.innerHTML =
    '<p><span class="spinner"></span> Retrieving specifications from uploaded Hyundai brochures...</p>';

  try {
    const data = await apiRequest("/api/compare", {
      method: "POST",
      body: JSON.stringify({
        vehicle_a: vehicleA,
        vehicle_b: vehicleB,
        comparison_type: comparisonType,
        focus_area: focusArea || null,
      }),
    });

    resultBody.innerHTML =
      renderMarkdown(data.comparison_markdown) + renderCitationsHtml(data.sources);
  } catch (err) {
    resultCard.style.display = "none";
    showAlert("compare-alert", err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate Comparison Table";
  }
}
