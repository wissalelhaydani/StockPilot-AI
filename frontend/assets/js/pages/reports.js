import { apiDownload } from "../api.js";
import { requireAuth } from "../auth.js";
import { initShell } from "../layout.js";
import { showToast } from "../utils.js";

(async function init() {
  const user = await requireAuth(["ADMIN", "STOCK_MANAGER", "ANALYST"]);
  if (!user) return;
  await initShell({ user, activeNav: "reports", breadcrumb: "Reports" });

  document.querySelectorAll(".btn-export").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const type = btn.dataset.type;
      const fmt = btn.dataset.fmt;
      try {
        await apiDownload(`/reports/export?type=${type}&format=${fmt}&days=90`, `stockpilot_${type}.${fmt}`);
        showToast(`Exported ${type} (${fmt.toUpperCase()})`, "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
})();
