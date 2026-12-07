async function initProfilePage() {
  initLayout("profile", "User Profile & Account");

  const form = document.getElementById("profile-form");
  form.addEventListener("submit", handleProfileUpdate);

  try {
    const user = await apiRequest("/api/auth/profile");
    document.getElementById("profile-name").value = user.full_name;
    document.getElementById("profile-email").value = user.email;
    document.getElementById("profile-created").textContent = formatDate(user.created_at);
  } catch (err) {
    showAlert("profile-alert", err.message, "error");
  }
}

async function handleProfileUpdate(e) {
  e.preventDefault();
  hideAlert("profile-alert");

  const fullName = document.getElementById("profile-name").value.trim();
  const btn = document.getElementById("save-profile-btn");

  btn.disabled = true;
  btn.textContent = "Saving...";

  try {
    const updatedUser = await apiRequest("/api/auth/profile", {
      method: "PUT",
      body: JSON.stringify({ full_name: fullName }),
    });
    setSession(getToken(), updatedUser);
    const miniName = document.getElementById("sidebar-user-name");
    if (miniName) miniName.textContent = updatedUser.full_name;
    showAlert("profile-alert", "Profile updated successfully.", "success");
  } catch (err) {
    showAlert("profile-alert", err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Save Changes";
  }
}
