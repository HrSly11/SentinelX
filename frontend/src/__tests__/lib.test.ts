import { describe, expect, it } from "vitest";
import {
  extractFilenameFromDisposition,
  formatBytes,
  formatDurationMs,
  formatDurationSeconds,
} from "@/lib/format";
import {
  CASE_STATUS_LABELS,
  SEVERITY_LABELS,
  getCaseStatusLabel,
  getEventTypeLabel,
  getSeverityLabel,
  getSourceTypeLabel,
} from "@/lib/labels";

describe("labels and format utilities", () => {
  it("maps contract enums to neutral Spanish UI labels", () => {
    expect(SEVERITY_LABELS.critical).toBe("Crítica");
    expect(CASE_STATUS_LABELS.investigating).toBe("En investigación");
    expect(getSeverityLabel("high")).toBe("Alta");
    expect(getCaseStatusLabel("resolved")).toBe("Resuelta");
    expect(getSourceTypeLabel("active_directory")).toBe("Active Directory");
    expect(getEventTypeLabel("vpn_auth_failure")).toBe("Fallo de autenticación VPN");
  });

  it("extracts filenames from Content-Disposition headers accurately", () => {
    expect(
      extractFilenameFromDisposition('attachment; filename="reporte-ejecutivo-2026.pdf"')
    ).toBe("reporte-ejecutivo-2026.pdf");

    expect(
      extractFilenameFromDisposition(
        "attachment; filename*=UTF-8''reporte%20correlaci%C3%B3n.xlsx"
      )
    ).toBe("reporte correlación.xlsx");

    expect(extractFilenameFromDisposition("attachment; filename=alertas.docx")).toBe(
      "alertas.docx"
    );

    expect(extractFilenameFromDisposition(null, "respaldo.pdf")).toBe("respaldo.pdf");
  });

  it("formats byte sizes and durations cleanly", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1536)).toBe("1.5 KB");
    expect(formatDurationSeconds(45)).toBe("45 s");
    expect(formatDurationSeconds(125)).toBe("2 min 5 s");
    expect(formatDurationMs(340)).toBe("340 ms");
    expect(formatDurationMs(2500)).toBe("2.50 s");
  });
});
