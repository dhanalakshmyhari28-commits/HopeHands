document.addEventListener("DOMContentLoaded", function () {
    console.log("HopeHands JavaScript Loaded");

    // CONTACT FORM
    const contactForm = document.getElementById("contactForm");
    const formMessage = document.getElementById("formMessage");
    const contactSubmitBtn = document.getElementById("contactSubmitBtn");

    if (contactForm) {
        contactForm.addEventListener("submit", async function (event) {
            event.preventDefault();

            const name = document.getElementById("name").value.trim();
            const email = document.getElementById("email").value.trim();
            const message = document.getElementById("message").value.trim();

            if (contactSubmitBtn) {
                contactSubmitBtn.disabled = true;
                contactSubmitBtn.textContent = "Sending...";
            }

            try {
                const response = await fetch("/contact", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ name, email, message })
                });

                const result = await response.json();
                formMessage.hidden = false;

                if (result.success) {
                    formMessage.className = "status-box ok";
                    formMessage.innerHTML = "";
                    const msgNode = document.createElement("div");
                    msgNode.textContent = result.message;
                    formMessage.appendChild(msgNode);

                    const refRow = document.createElement("div");
                    refRow.innerHTML =
                        'Reference ID: <span class="ref-chip">' +
                        escapeHtml(result.reference) +
                        '</span> <button type="button" class="copy-btn" id="copyRefBtn">Copy</button>';
                    formMessage.appendChild(refRow);

                    const copyBtn = document.getElementById("copyRefBtn");
                    if (copyBtn) {
                        copyBtn.addEventListener("click", function () {
                            navigator.clipboard?.writeText(result.reference);
                            copyBtn.textContent = "Copied!";
                            setTimeout(() => (copyBtn.textContent = "Copy"), 2000);
                        });
                    }

                    // Pre-fill Check Reply form for convenience
                    const replyEmail = document.getElementById("replyEmail");
                    const replyRef = document.getElementById("reference");
                    if (replyEmail) replyEmail.value = email;
                    if (replyRef) replyRef.value = result.reference;

                    contactForm.reset();
                } else {
                    formMessage.className = "status-box err";
                    formMessage.textContent = result.message || "Something went wrong.";
                }
            } catch (error) {
                formMessage.hidden = false;
                formMessage.className = "status-box err";
                formMessage.textContent = "Server connection failed. Please try again.";
                console.error("Contact Error:", error);
            } finally {
                if (contactSubmitBtn) {
                    contactSubmitBtn.disabled = false;
                    contactSubmitBtn.textContent = "Send Message";
                }
            }
        });
    }

    // ADMIN RESPONSE FORM
    const replyForm = document.getElementById("replyForm");
    const replyResult = document.getElementById("replyResult");

    if (replyForm) {
        replyForm.addEventListener("submit", async function (event) {
            event.preventDefault();

            const email = document.getElementById("replyEmail").value.trim();
            const reference = document.getElementById("reference").value.trim();

            replyResult.hidden = false;
            replyResult.className = "status-box";
            replyResult.textContent = "Checking...";

            try {
                const response = await fetch("/check-reply", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ email, reference })
                });

                const result = await response.json();

                if (result.success) {
                    replyResult.className = "status-box ok";
                    if (result.reply) {
                        replyResult.innerHTML =
                            "<strong>Admin Reply:</strong><br>" +
                            escapeHtml(result.reply);
                    } else {
                        replyResult.textContent = result.message;
                    }
                } else {
                    replyResult.className = "status-box err";
                    replyResult.textContent = result.message;
                }
            } catch (error) {
                replyResult.className = "status-box err";
                replyResult.textContent = "Unable to connect to server.";
                console.error("Reply Error:", error);
            }
        });
    }
});

// DONATE MODAL
function openDonateModal() {
    const modal = document.getElementById("donateModal");
    if (modal) modal.hidden = false;
}

function closeDonateModal() {
    const modal = document.getElementById("donateModal");
    if (modal) modal.hidden = true;
}

// Keep legacy function name working if referenced
function showMessage() {
    openDonateModal();
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}
