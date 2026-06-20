document.addEventListener("DOMContentLoaded", () => {
  const backendUrl = "/set-timer";
  const botonLevantarse = document.getElementById("botonLevantarse");
  let interval = null;
  let startTime = null;

  function createTimerOverlay() {
    const existing = document.getElementById("timerOverlay");
    if (existing) return;

    const overlay = document.createElement("div");
    overlay.id = "timerOverlay";
    overlay.style.position = "fixed";
    overlay.style.top = "0";
    overlay.style.left = "0";
    overlay.style.width = "100%";
    overlay.style.height = "100%";
    overlay.style.background = "rgba(220,220,220,0.95)";
    overlay.style.display = "flex";
    overlay.style.flexDirection = "column";
    overlay.style.alignItems = "center";
    overlay.style.justifyContent = "center";
    overlay.style.zIndex = "9999";

    const timeDisplay = document.createElement("p");
    timeDisplay.id = "timerDisplay";
    timeDisplay.style.fontSize = "2rem";
    timeDisplay.style.fontWeight = "bold";
    timeDisplay.textContent = "⏱ 00:00";

    const finishButton = document.createElement("button");
    finishButton.textContent = "Finalizar";
    finishButton.style.background = "#3b82f6";
    finishButton.style.padding = "40px";
    finishButton.style.borderRadius = "20px";
    finishButton.style.color = "white";
    finishButton.style.fontSize = "1.5rem";
    finishButton.style.marginTop = "20px";

    finishButton.addEventListener("click", handleFinish);

    overlay.appendChild(timeDisplay);
    overlay.appendChild(finishButton);
    document.body.appendChild(overlay);
  }

  async function getUser() {
    try {
      const data = await fetch("/me", {
        method: "GET",
        credentials: "include",
      });
      const dataJson = await data.json();
      return dataJson.id;
    } catch (err) {
      alert("Ocurrió un error " + err);
    }
  }

  function startInterval() {
    if (!startTime) return;

    if (interval) clearInterval(interval);

    interval = setInterval(() => {
      if (!startTime) return;

      const elapsedSeconds = Math.floor((Date.now() - startTime) / 1000);
      const minutes = Math.floor(elapsedSeconds / 60);
      const seconds = elapsedSeconds % 60;

      const timerDisplay = document.getElementById("timerDisplay");
      if (timerDisplay) {
        timerDisplay.textContent = `⏱ ${String(minutes).padStart(
          2,
          "0"
        )}:${String(seconds).padStart(2, "0")}`;
      }
    }, 1000);
  }

  function startTimer() {
    const storedActive = localStorage.getItem("timerActive") === "true";
    const storedStart = localStorage.getItem("timerStart");

    if (storedActive && storedStart) {
      startTime = parseInt(storedStart, 10);
      createTimerOverlay();
      startInterval();
      return;
    }

    startTime = Date.now();
    localStorage.setItem("timerActive", "true");
    localStorage.setItem("timerStart", String(startTime));

    createTimerOverlay();
    startInterval();
  }

  async function handleFinish() {
    clearInterval(interval);
    interval = null;

    const storedStart = localStorage.getItem("timerStart");
    if (!storedStart) {
      return;
    }

    const startMs = parseInt(storedStart, 10);
    const elapsedSeconds = Math.floor((Date.now() - startMs) / 1000);
    const minutes = Math.floor(elapsedSeconds / 60);
    const seconds = elapsedSeconds % 60;

    try {
      const idUser = await getUser();
      const record = { minutes, seconds, idUser };

      const res = await fetch(`${backendUrl}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(record),
        credentials: "include",
      });
    } catch (error) {
      console.error("Error al guardar:", error);
    }

    const overlay = document.getElementById("timerOverlay");
    if (overlay) overlay.remove();

    startTime = null;
    localStorage.removeItem("timerActive");
    localStorage.removeItem("timerStart");
  }

  (function restoreTimerIfNeeded() {
    const storedActive = localStorage.getItem("timerActive") === "true";
    const storedStart = localStorage.getItem("timerStart");

    if (storedActive && storedStart) {
      startTime = parseInt(storedStart, 10);
      createTimerOverlay();
      startInterval();
    }
  })();

  botonLevantarse.addEventListener("click", startTimer);
});
