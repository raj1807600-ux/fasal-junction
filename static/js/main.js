// Subtle UI click sound synthesizer (Web Audio API - zero external files)
const UiClickSound = (() => {
    let audioCtx = null;
    let lastPlayedAt = 0;

    const getCtx = () => {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return null;
        if (!audioCtx) {
            audioCtx = new AudioCtx();
        }
        if (audioCtx.state === "suspended") {
            audioCtx.resume().catch(() => {});
        }
        return audioCtx;
    };

    const play = () => {
        const nowMs = performance.now();
        if (nowMs - lastPlayedAt < 45) return;
        lastPlayedAt = nowMs;

        const ctx = getCtx();
        if (!ctx) return;

        const t = ctx.currentTime;
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.type = "triangle";
        osc.frequency.setValueAtTime(920, t);
        osc.frequency.exponentialRampToValueAtTime(320, t + 0.028);

        gain.gain.setValueAtTime(0.001, t);
        gain.gain.linearRampToValueAtTime(0.14, t + 0.003);
        gain.gain.exponentialRampToValueAtTime(0.001, t + 0.032);

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.start(t);
        osc.stop(t + 0.035);
    };

    return { play };
})();

document.addEventListener("DOMContentLoaded", () => {
    const interactiveSelector = [
        "a",
        "button",
        ".btn",
        "select",
        "option",
        "label",
        'input[type="checkbox"]',
        'input[type="radio"]',
        'input[type="submit"]',
        ".nav-link",
        ".dropdown-item",
        ".form-check-input",
        '[role="button"]',
        ".kd-card-hover",
    ].join(", ");

    const triggerOptionPop = (el) => {
        if (!el) return;
        const popTarget = el.closest(".btn, .nav-link, .dropdown-item, .form-select, .form-check, .kd-card-hover, label") || el;
        popTarget.classList.remove("fj-option-pop");
        void popTarget.offsetWidth; // restart animation cleanly
        popTarget.classList.add("fj-option-pop");
        setTimeout(() => popTarget.classList.remove("fj-option-pop"), 340);
    };

    // Play immediately on pointer press so navigation/submit doesn't cut it off
    document.addEventListener(
        "pointerdown",
        (e) => {
            const target = e.target.closest(interactiveSelector);
            if (!target || target.disabled) return;
            UiClickSound.play();
            triggerOptionPop(target);
        },
        { passive: true }
    );

    // Play when selecting an option in <select>, radio, or checkbox (mouse or keyboard)
    document.addEventListener("change", (e) => {
        if (e.target.matches('select, input[type="checkbox"], input[type="radio"]')) {
            UiClickSound.play();
            triggerOptionPop(e.target);
            if (e.target.matches("select")) {
                e.target.classList.add("fj-option-selected");
            }
        }
    });

    // Play on keyboard Enter/Space activation for buttons/links
    document.addEventListener("keydown", (e) => {
        if (e.key !== "Enter" && e.key !== " ") return;
        const target = e.target.closest('a, button, .btn, .nav-link, .dropdown-item, [role="button"]');
        if (target && !target.disabled) {
            UiClickSound.play();
            triggerOptionPop(target);
        }
    });

    // Auto-dismiss non-error alerts after 5 seconds
    document.querySelectorAll(".alert.auto-dismiss").forEach((alertEl) => {
        setTimeout(() => {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
            bsAlert.close();
        }, 5000);
    });

    // Live image preview on farmer product form
    const imgInput = document.getElementById("productImageInput");
    const imgPreview = document.getElementById("productImagePreview");
    if (imgInput && imgPreview) {
        imgInput.addEventListener("change", (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                imgPreview.src = ev.target.result;
                imgPreview.classList.remove("d-none");
            };
            reader.readAsDataURL(file);
        });
    }

    // Live price transparency estimator in product form
    const farmPriceInput = document.getElementById("farmPriceInput");
    const mandiPriceInput = document.getElementById("mandiPriceInput");
    const savingsBadge = document.getElementById("liveSavingsBadge");
    const updatePriceCalc = () => {
        if (!farmPriceInput || !mandiPriceInput || !savingsBadge) return;
        const fp = parseFloat(farmPriceInput.value) || 0;
        const mp = parseFloat(mandiPriceInput.value) || 0;
        if (fp > 0 && mp > fp) {
            const pct = Math.round(((mp - fp) / mp) * 100);
            savingsBadge.textContent = `Consumer saves ${pct}% vs Mandi (₹${(mp - fp).toFixed(2)} saved/unit)`;
            savingsBadge.className = "badge bg-success-subtle text-success border border-success-subtle px-3 py-2";
        } else if (fp > 0) {
            const est = (fp * 1.32).toFixed(2);
            savingsBadge.textContent = `Default Mandi Benchmark: ₹${est} (~24% consumer savings)`;
            savingsBadge.className = "badge bg-light text-secondary border px-3 py-2";
        }
    };
    if (farmPriceInput && mandiPriceInput) {
        farmPriceInput.addEventListener("input", updatePriceCalc);
        mandiPriceInput.addEventListener("input", updatePriceCalc);
        updatePriceCalc();
    }

    // Interactive 3D Parallax Tilt + Dynamic Gloss Sheen on Hero, Product & Category Images
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        // Continuous video-like orbital 3D camera loop for the Hero Farmer Diorama
        const heroStage = document.querySelector(".fj-3d-stage");
        if (heroStage) {
            let hoverActive = false;
            let targetRx = 0;
            let targetRy = 0;
            let curRx = 0;
            let curRy = 0;

            heroStage.addEventListener("pointermove", (e) => {
                if (e.pointerType === "touch") return;
                hoverActive = true;
                const rect = heroStage.getBoundingClientRect();
                const px = (e.clientX - rect.left) / rect.width;
                const py = (e.clientY - rect.top) / rect.height;
                targetRx = (0.5 - py) * 14;
                targetRy = (px - 0.5) * 16;
                heroStage.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
                heroStage.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
            });

            heroStage.addEventListener("pointerleave", () => {
                hoverActive = false;
                heroStage.style.removeProperty("--mx");
                heroStage.style.removeProperty("--my");
            });

            const startTime = performance.now();
            const animateHeroCamera = (now) => {
                const t = (now - startTime) * 0.001;
                // Smooth multi-frequency harmonic camera orbit (video-like motion)
                const autoRx = Math.sin(t * 0.85) * 3.8 + Math.cos(t * 0.42) * 1.4;
                const autoRy = Math.cos(t * 0.65) * 5.2 + Math.sin(t * 0.31) * 1.8;
                const camY = Math.sin(t * 1.1) * 6;

                const desiredRx = hoverActive ? targetRx : autoRx;
                const desiredRy = hoverActive ? targetRy : autoRy;

                curRx += (desiredRx - curRx) * 0.08;
                curRy += (desiredRy - curRy) * 0.08;

                heroStage.style.setProperty("--rx", `${curRx.toFixed(2)}deg`);
                heroStage.style.setProperty("--ry", `${curRy.toFixed(2)}deg`);
                heroStage.style.setProperty("--cam-y", `${camY.toFixed(2)}px`);

                requestAnimationFrame(animateHeroCamera);
            };
            requestAnimationFrame(animateHeroCamera);

            // Multi-Scene 3D Crop Commercial Ad Reel Controller
            const slides = Array.from(heroStage.querySelectorAll(".fj-ad-slide"));
            const segs = Array.from(heroStage.querySelectorAll(".fj-ad-seg"));
            const eyebrowEl = document.getElementById("fjAdEyebrow");
            const titleEl = document.getElementById("fjAdTitle");
            const ctaEl = document.getElementById("fjAdCta");
            const toggleBtn = document.getElementById("fjAdToggle");
            const nextBtn = document.getElementById("fjAdNext");

            if (slides.length > 1) {
                let idx = 0;
                let paused = false;
                let timerId = null;

                const showSlide = (nextIdx) => {
                    idx = (nextIdx + slides.length) % slides.length;
                    slides.forEach((s, i) => s.classList.toggle("active", i === idx));
                    segs.forEach((seg, i) => {
                        seg.classList.remove("active", "done");
                        if (i < idx) seg.classList.add("done");
                        if (i === idx) {
                            void seg.offsetWidth; // restart progress bar fill cleanly
                            seg.classList.add("active");
                        }
                    });
                    const activeSlide = slides[idx];
                    if (eyebrowEl) eyebrowEl.textContent = activeSlide.dataset.eyebrow || "";
                    if (titleEl) titleEl.textContent = activeSlide.dataset.title || "";
                    if (ctaEl) {
                        ctaEl.textContent = activeSlide.dataset.cta || "Explore";
                        if (activeSlide.dataset.href) ctaEl.href = activeSlide.dataset.href;
                    }
                };

                const scheduleNext = () => {
                    clearTimeout(timerId);
                    if (!paused) {
                        timerId = setTimeout(() => {
                            showSlide(idx + 1);
                            scheduleNext();
                        }, 3800);
                    }
                };

                if (toggleBtn) {
                    toggleBtn.addEventListener("click", () => {
                        paused = !paused;
                        heroStage.classList.toggle("is-paused", paused);
                        toggleBtn.innerHTML = paused
                            ? '<i class="fa-solid fa-play"></i>'
                            : '<i class="fa-solid fa-pause"></i>';
                        if (paused) clearTimeout(timerId);
                        else scheduleNext();
                    });
                }

                if (nextBtn) {
                    nextBtn.addEventListener("click", () => {
                        showSlide(idx + 1);
                        scheduleNext();
                    });
                }

                scheduleNext();
            }
        }

        document.querySelectorAll(".kd-card-hover, .kd-detail-3d").forEach((el) => {
            const maxTilt = el.classList.contains("kd-detail-3d") ? 9 : 7;
            let rafId = null;

            el.addEventListener("pointermove", (e) => {
                if (e.pointerType === "touch") return;
                const rect = el.getBoundingClientRect();
                const px = (e.clientX - rect.left) / rect.width;
                const py = (e.clientY - rect.top) / rect.height;
                const rx = (0.5 - py) * maxTilt * 2;
                const ry = (px - 0.5) * maxTilt * 2;

                if (rafId) cancelAnimationFrame(rafId);
                rafId = requestAnimationFrame(() => {
                    el.style.setProperty("--rx", `${rx.toFixed(2)}deg`);
                    el.style.setProperty("--ry", `${ry.toFixed(2)}deg`);
                    el.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
                    el.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
                });
            });

            el.addEventListener("pointerleave", () => {
                if (rafId) cancelAnimationFrame(rafId);
                el.style.removeProperty("--rx");
                el.style.removeProperty("--ry");
                el.style.removeProperty("--mx");
                el.style.removeProperty("--my");
            });
        });
    }

    // Light / Dark Mode Theme Switcher
    const themeToggleBtn = document.getElementById("fjThemeToggle");
    const themeIcon = document.getElementById("fjThemeIcon");
    const themeText = document.getElementById("fjThemeText");

    const applyTheme = (theme) => {
        document.documentElement.setAttribute("data-theme", theme);
        document.documentElement.setAttribute("data-bs-theme", theme);
        localStorage.setItem("fj_theme", theme);
        if (themeIcon) {
            themeIcon.className = theme === "dark" ? "fa-solid fa-sun text-warning" : "fa-solid fa-moon";
        }
        if (themeText) {
            themeText.textContent = theme === "dark" ? "Light" : "Dark";
        }
        if (typeof Chart !== "undefined") {
            Chart.defaults.color = theme === "dark" ? "#cfe3da" : "#5f6c64";
            Chart.defaults.borderColor = theme === "dark" ? "rgba(167, 243, 208, 0.12)" : "rgba(0, 0, 0, 0.08)";
        }
    };

    applyTheme(localStorage.getItem("fj_theme") || "light");

    if (themeToggleBtn) {
        themeToggleBtn.addEventListener("click", () => {
            const current = document.documentElement.getAttribute("data-theme") || "light";
            applyTheme(current === "dark" ? "light" : "dark");
        });
    }

    // Fasal AI Buyer Chatbot Controller
    const aiWidget = document.getElementById("fjAiWidget");
    const aiToggle = document.getElementById("fjAiToggle");
    const aiWindow = document.getElementById("fjAiWindow");
    const aiClose = document.getElementById("fjAiClose");
    const aiForm = document.getElementById("fjAiForm");
    const aiInput = document.getElementById("fjAiInput");
    const aiMessages = document.getElementById("fjAiMessages");

    if (aiWidget && aiToggle && aiWindow && aiForm && aiInput && aiMessages) {
        const csrfToken = aiWidget.dataset.csrf || "";

        const formatSafeReply = (rawText) => {
            const escaped = rawText
                .replace(/&/g, "&amp;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;");
            return escaped
                .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
                .replace(/\*([^*]+)\*/g, "<em>$1</em>")
                .replace(/\[([^\]]+)\]\((\/[^)\s]+)\)/g, '<a href="$2">$1</a>')
                .replace(/\n/g, "<br>");
        };

        const appendMsg = (text, sender, isHtml = false) => {
            const div = document.createElement("div");
            div.className = `fj-ai-msg ${sender}`;
            if (isHtml) div.innerHTML = text;
            else div.textContent = text;
            aiMessages.appendChild(div);
            aiMessages.scrollTop = aiMessages.scrollHeight;
            return div;
        };

        const sendQuestion = async (questionText) => {
            const q = questionText.trim();
            if (!q) return;
            appendMsg(q, "user");
            aiInput.value = "";
            const typingEl = appendMsg("Fasal AI is checking live prices...", "bot");

            try {
                const res = await fetch("/api/ai-chat", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRF-Token": csrfToken,
                    },
                    body: JSON.stringify({ message: q }),
                });
                const data = await res.json();
                typingEl.innerHTML = formatSafeReply(data.reply || data.error || "Unable to reply right now.");
            } catch (_err) {
                typingEl.textContent = "Network error. Please try again.";
            }
            aiMessages.scrollTop = aiMessages.scrollHeight;
        };

        aiToggle.addEventListener("click", () => {
            aiWindow.classList.toggle("d-none");
            if (!aiWindow.classList.contains("d-none")) aiInput.focus();
        });

        if (aiClose) {
            aiClose.addEventListener("click", () => aiWindow.classList.add("d-none"));
        }

        aiWidget.querySelectorAll(".fj-ai-chip").forEach((chip) => {
            chip.addEventListener("click", () => {
                UiClickSound.play();
                sendQuestion(chip.dataset.q || chip.textContent);
            });
        });

        aiForm.addEventListener("submit", (e) => {
            e.preventDefault();
            UiClickSound.play();
            sendQuestion(aiInput.value);
        });
    }
});

// Helper for 1-click demo login buttons
function fillDemoCredentials(email, password) {
    const emailEl = document.getElementById("loginEmail");
    const passEl = document.getElementById("loginPassword");
    const formEl = document.getElementById("loginForm");
    if (emailEl && passEl && formEl) {
        emailEl.value = email;
        passEl.value = password;
        formEl.submit();
    }
}
