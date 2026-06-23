(function () {
  const inputs = Array.from(document.querySelectorAll(".score-input"));
  if (!inputs.length) {
    return;
  }

  const byPosition = new Map();
  const summary = document.querySelector("#paste-summary");
  inputs.forEach((input) => {
    input.dataset.savedValue = input.value;
    byPosition.set(`${input.dataset.row}:${input.dataset.col}`, input);
  });

  function focusCell(row, col) {
    const target = byPosition.get(`${row}:${col}`);
    if (target) {
      target.focus();
      target.select();
    }
  }

  inputs.forEach((input) => {
    input.addEventListener("keydown", (event) => {
      const row = Number(input.dataset.row);
      const col = Number(input.dataset.col);
      if (event.key === "ArrowRight") {
        event.preventDefault();
        focusCell(row, col + 1);
      }
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        focusCell(row, col - 1);
      }
      if (event.key === "ArrowDown") {
        event.preventDefault();
        focusCell(row + 1, col);
      }
      if (event.key === "ArrowUp") {
        event.preventDefault();
        focusCell(row - 1, col);
      }
      if (event.key === "Enter") {
        event.preventDefault();
        input.form.requestSubmit();
      }
      if (event.key === "Escape") {
        event.preventDefault();
        input.value = input.dataset.savedValue || "";
        input.blur();
      }
    });

    input.addEventListener("paste", async (event) => {
      const text = event.clipboardData && event.clipboardData.getData("text/plain");
      if (!text || (!text.includes("\t") && !text.includes("\n"))) {
        return;
      }
      event.preventDefault();
      const startRow = Number(input.dataset.row);
      const startCol = Number(input.dataset.col);
      const rows = text.replace(/\r/g, "").replace(/\n$/, "").split("\n").map((line) => line.split("\t"));
      const cells = [];
      let overflowCount = 0;

      rows.forEach((rowValues, rowOffset) => {
        rowValues.forEach((value, colOffset) => {
          const row = startRow + rowOffset;
          const col = startCol + colOffset;
          const target = byPosition.get(`${row}:${col}`);
          if (!target) {
            overflowCount += 1;
            return;
          }
          target.classList.remove("cell-error", "cell-saved");
          cells.push({
            row,
            col,
            student_id: Number(target.dataset.studentId),
            assessment_id: Number(target.dataset.assessmentId),
            score: value.trim(),
          });
          target.value = value.trim();
        });
      });

      if (!cells.length && overflowCount) {
        showSummary(`Paste skipped ${overflowCount} cells outside the grid.`, "error");
        return;
      }

      showSummary("Saving pasted scores...", "pending");
      try {
        const response = await fetch(`${window.location.pathname}/scores/bulk`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ cells, overflow_count: overflowCount }),
        });
        const result = await response.json();
        cells.forEach((cell) => {
          const target = byPosition.get(`${cell.row}:${cell.col}`);
          if (target) {
            target.classList.add("cell-saved");
            target.dataset.savedValue = target.value;
            const state = target.closest("td").querySelector(".save-state");
            if (state) {
              state.textContent = "Valid";
            }
          }
        });
        result.errors.forEach((error) => {
          const target = byPosition.get(`${error.row}:${error.col}`);
          if (target) {
            target.classList.remove("cell-saved");
            target.classList.add("cell-error");
            target.title = error.message;
            const state = target.closest("td").querySelector(".save-state");
            if (state) {
              state.textContent = error.message;
            }
          }
        });
        const tone = result.rejected ? "error" : "success";
        const overflowText = result.overflow_count ? ` ${result.overflow_count} outside the grid.` : "";
        showSummary(
          `Paste complete: ${result.accepted} saved, ${result.unchanged} unchanged, ${result.rejected} rejected.${overflowText}`,
          tone
        );
      } catch (error) {
        showSummary("Paste could not be saved. Please try again.", "error");
      }
    });
  });

  function showSummary(message, tone) {
    if (!summary) {
      return;
    }
    summary.hidden = false;
    summary.textContent = message;
    summary.dataset.tone = tone;
  }
})();
