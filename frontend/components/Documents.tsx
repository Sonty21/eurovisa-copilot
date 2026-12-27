import { useState } from "react";
import { Download, FileUp } from "lucide-react";
import { Popup, message } from "./Popup";
import { LiquidButton } from "./Motion";
import { Job } from "../lib/api";
import type { Content } from "pdfmake/interfaces";

async function readCV(file: File) {
  if (file.size > 6 * 1024 * 1024)
    throw Error("Choose a PDF, DOCX or TXT file under 6 MB.");
  if (/\.txt$/i.test(file.name)) return file.text();
  if (/\.docx$/i.test(file.name)) {
    const { unzipSync, strFromU8 } = await import("fflate");
    const files = unzipSync(new Uint8Array(await file.arrayBuffer()), {
      filter: (f) =>
        f.name === "word/document.xml" && f.originalSize < 12000000,
    });
    const data = files["word/document.xml"];
    if (!data) throw Error("Invalid or oversized DOCX document.");
    const xml = new DOMParser().parseFromString(
      strFromU8(data),
      "application/xml",
    );
    const text = Array.from(xml.getElementsByTagNameNS("*", "p"), (p) =>
      Array.from(p.getElementsByTagNameNS("*", "t"), (t) => t.textContent).join(
        "",
      ),
    )
      .join("\n")
      .trim();
    if (!text) throw Error("No text found in DOCX.");
    return text;
  }
  if (!/\.pdf$/i.test(file.name))
    throw Error("Choose a PDF, DOCX or TXT file.");
  const pdf = await import("pdfjs-dist");
  pdf.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url,
  ).toString();
  const task = pdf.getDocument({
    data: await file.arrayBuffer(),
  });
  try {
    const doc = await task.promise;
    if (doc.numPages > 30)
      throw Error("Please upload a CV with 30 pages or fewer.");
    let text = "";
    for (let i = 1; i <= doc.numPages; i++) {
      const page = await doc.getPage(i);
      const content = await page.getTextContent();
      text +=
        content.items
          .map((x) => ("str" in x ? x.str + (x.hasEOL ? "\n" : " ") : ""))
          .join("") + "\n";
    }
    if (!text.trim())
      throw Error(
        "No selectable text found. Paste your CV or upload a text-based PDF.",
      );
    return text.trim();
  } finally {
    await task.destroy();
  }
}

export function ResumeDrawer({
  value,
  save,
  close,
}: {
  value: string;
  save: (s: string) => void;
  close: () => void;
}) {
  const [text, edit] = useState(value),
    [busy, wait] = useState(false),
    [err, warn] = useState("");
  return (
    <Popup drawer close={close}>
      <h2 id="heading">My Resume</h2>
      <p className="text-slate-400 my-4">
        Saved on this browser. In live mode, saving and running agents sends
        your CV to the configured AI provider. Anyone with access to this
        browser profile can read it.
      </p>
      <label className="upload panel flex items-center gap-3 cursor-pointer">
        <FileUp /> {busy ? "Reading…" : "Upload CV · PDF, DOCX or TXT"}
        <input
          type="file"
          className="sr-only"
          accept=".pdf,.docx,.txt"
          disabled={busy}
          onChange={async (e) => {
            const f = e.currentTarget.files?.[0];
            e.currentTarget.value = "";
            if (!f) return;
            wait(true);
            warn("");
            try {
              edit(await readCV(f));
            } catch (e) {
              warn(message(e));
            } finally {
              wait(false);
            }
          }}
        />
      </label>
      <textarea
        className="mt-4"
        rows={18}
        aria-label="Master resume"
        placeholder="Paste your CV here…"
        value={text}
        disabled={busy}
        onChange={(e) => edit(e.target.value)}
      />
      <p className="text-slate-400 my-2">
        {text.length.toLocaleString()} / 25,000 characters
      </p>
      {err && <p role="alert">{err}</p>}
      <div className="flex gap-3 mt-3">
        <LiquidButton
          disabled={busy || !text.trim() || text.length > 25000}
          className="primary"
          onClick={() => {
            try {
              save(text.trim());
            } catch (e) {
              warn(message(e));
            }
          }}
        >
          Save Resume
        </LiquidButton>
        {value && (
          <LiquidButton className="secondary" onClick={() => save("")}>
            Remove saved CV
          </LiquidButton>
        )}
      </div>
    </Popup>
  );
}

export function DownloadPDF({
  job,
  resume = "",
  letter = false,
  bullets = [],
}: {
  job: Job;
  resume?: string;
  letter?: boolean;
  bullets?: string[];
}) {
  const [error, warn] = useState(""),
    [busy, wait] = useState(false);
  async function download() {
    wait(true);
    warn("");
    try {
      const [{ default: pdf }, { default: fonts }] = await Promise.all([
        import("pdfmake/build/pdfmake"),
        import("pdfmake/build/vfs_fonts"),
      ]);
      const s = job.results.scout;
      const label = letter ? "Cover letter" : "Resume";
      const title = s.title + " · " + s.company;
      const content: Content[] = [
        {
          text: label.toUpperCase(),
          fontSize: 10,
          color: "#36537b",
          bold: true,
        },
        { text: title, fontSize: 18, bold: true, margin: [0, 4, 0, 18] },
      ];
      if (letter) content.push({ text: job.results.letter!.cover_letter });
      else {
        if (resume.trim()) content.push({ text: resume.trim() });
        const highlights = bullets.filter((line) => !resume.includes(line));
        if (highlights.length)
          content.push(
            {
              text: "Relevant experience",
              bold: true,
              fontSize: 13,
              margin: [0, 14, 0, 5],
              headlineLevel: 1,
            },
            { ul: highlights },
          );
        if (!resume.trim() && !highlights.length)
          throw Error("Add a CV and run Copilot before exporting.");
      }
      const doc = pdf.createPdf(
        {
          info: { title: label + " — " + title },
          pageSize: "A4",
          pageMargins: [48, 46, 48, 48],
          defaultStyle: {
            font: "Roboto",
            fontSize: 11,
            lineHeight: 1.28,
            color: "#162437",
          },
          content,
          pageBreakBefore: (node, following) =>
            node.headlineLevel === 1 && following.length === 0,
        },
        undefined,
        undefined,
        fonts,
      );
      doc.download(
        (label + "-" + s.company).replace(/[^a-z0-9.-]+/gi, "-") + ".pdf",
      );
    } catch (e) {
      warn(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <LiquidButton
        className="primary my-3 mr-2"
        disabled={busy}
        onClick={download}
      >
        <Download size={15} />
        {busy ? "Preparing…" : "Download PDF"}
      </LiquidButton>
      {error && <p role="alert">{error}</p>}
    </>
  );
}
