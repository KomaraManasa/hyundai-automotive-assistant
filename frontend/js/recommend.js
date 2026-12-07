function initRecommendPage() {
  initLayout("recommend", "Personalized Vehicle Recommendation");

  const form = document.getElementById("recommend-form");
  form.addEventListener("submit", handleRecommendation);
}

async function handleRecommendation(e) {
  e.preventDefault();
  hideAlert("recommend-alert");

  const payload = {
    budget: document.getElementById("budget").value.trim(),
    passengers: parseInt(document.getElementById("passengers").value, 10),
    fuel_preference: document.getElementById("fuel-preference").value,
    daily_usage: document.getElementById("daily-usage").value.trim(),
    performance_expectation: document.getElementById("performance").value.trim(),
    safety_requirements: document.getElementById("safety").value.trim(),
    comfort_tech_preferences: document.getElementById("comfort-tech").value.trim(),
  };

  const btn = document.getElementById("recommend-btn");
  const resultCard = document.getElementById("recommend-result-card");
  const resultBody = document.getElementById("recommend-result-body");

  btn.disabled = true;
  btn.textContent = "Analyzing Brochures...";
  resultCard.style.display = "block";
  resultBody.innerHTML =
    '<p><span class="spinner"></span> Matching your preferences against uploaded Hyundai brochures...</p>';

  try {
    const data = await apiRequest("/api/recommend", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    resultBody.innerHTML =
      renderMarkdown(data.recommendation_markdown) + renderCitationsHtml(data.sources);
  } catch (err) {
    resultCard.style.display = "none";
    showAlert("recommend-alert", err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Get Personalized Recommendation";
  }
}
