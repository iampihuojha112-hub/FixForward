
"use client";

import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useOrg } from "@/lib/session";
import { useApi } from "@/lib/useApi";
import { api } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { Async } from "@/components/State";
import { PriorityBadge, StatusBadge } from "@/components/Badges";
import EvidenceImage from "@/components/EvidenceImage";

const STATUSES = [
  "under_review",
  "in_progress",
  "resolved",
  "verified",
  "reopened"
];

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations();
  const locale = useLocale();
  const { orgId, role } = useOrg();
  const admin = role === "admin";

  const base = `/api/orgs/${orgId}`;

  const { data, loading, error, reload, setData } =
    useApi<any>(`${base}/reports/${id}`);

  const assignees = useApi<any[]>(
    admin ? `${base}/assignees` : null
  );

  const [msg, setMsg] = useState("");
  const [ai, setAi] = useState<any>(null);
  const [statusSaving, setStatusSaving] = useState(false);

  const [f, setF] = useState({
    info: "",
    reply: "",
    reopen: "",
    note: "",
    reason: "",
    prio: "medium",
    assignee: "",
    resolution: ""
  });

  const upload = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (data) {
      setF(x => ({
        ...x,
        resolution: data.report.resolution_summary ?? ""
      }));
    }
  }, [data]);

  const run = async (
    fn: () => Promise<any>,
    after?: () => void
  ) => {
    setMsg("");

    try {
      await fn();
      after?.();
      await reload();
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  const changeStatus = async (nextStatus: string) => {
    if (!data?.report || statusSaving) return;

    const previousStatus = data.report.status;

    setMsg("");
    setStatusSaving(true);

    // Update the screen immediately.
    setData((current: any) =>
      current
        ? {
          ...current,
          report: {
            ...current.report,
            status: nextStatus
          }
        }
        : current
    );

    try {
      const updatedReport = await api(
        `${base}/reports/${id}/status`,
        {
          method: "PATCH",
          json: { status: nextStatus }
        }
      );

      // Synchronise with the server response.
      setData((current: any) =>
        current
          ? {
            ...current,
            report: {
              ...current.report,
              ...updatedReport
            }
          }
          : current
      );

      // Refresh history and other details in the background.
      void reload();

    } catch (e: any) {
      // Restore the previous status if saving fails.
      setData((current: any) =>
        current
          ? {
            ...current,
            report: {
              ...current.report,
              status: previousStatus
            }
          }
          : current
      );

      setMsg(e.message);
    } finally {
      setStatusSaving(false);
    }
  };

  const r = data?.report;

  async function addPhoto(kind: "issue" | "repair") {
    const file = upload.current?.files?.[0];

    if (!file) return;

    const path = `${orgId}/${id}/${crypto.randomUUID()}-${file.name.replace(/[^\w.-]/g, "_")}`;

    const up = await supabase.storage
      .from("evidence")
      .upload(path, file, {
        contentType: file.type
      });

    if (up.error) {
      throw new Error(up.error.message);
    }

    await api(`${base}/reports/${id}/evidence`, {
      method: "POST",
      json: {
        storage_path: path,
        kind
      }
    });

    if (kind === "issue") {
      await api(`${base}/reports/${id}/analyze`, {
        method: "POST"
      }).catch(() => { });
    }

    if (upload.current) {
      upload.current.value = "";
    }
  }

  async function analyze(force: boolean) {
    const res = await api(
      `${base}/reports/${id}/analyze?force=${force}`,
      { method: "POST" }
    );

    if (res.state !== "ok") {
      throw new Error(
        res.state === "not_configured"
          ? t("ui.cvNotConfigured")
          : res.message
      );
    }
  }

  const detFor = (evId: string) =>
    (data?.detections ?? [])
      .filter((d: any) => d.evidence_id === evId)
      .flatMap((d: any) => d.results ?? []);

  const kindLabel = (k: string) =>
    ({
      info_request: t("ui.requestInfo"),
      reporter_response: t("ui.reply"),
      reopen_request: t("ui.reopen"),
      note: t("ui.notes")
    } as any)[k] ?? k;

  return (
    <Async loading={loading} error={error}>
      {r && (
        <div className="space-y-8 max-w-4xl">

          <div>
            <h1 className="text-3xl font-bold">{r.title}</h1>

            <div className="mt-3 flex flex-wrap gap-4 items-center">
              <StatusBadge value={r.status} />
              <PriorityBadge value={r.priority} />

              <span className="text-sm text-paper/60">
                {r.created_at.slice(0, 10)}
              </span>

              {r.latitude != null && (
                <span className="text-xs text-paper/50">
                  {r.latitude.toFixed(5)}, {r.longitude.toFixed(5)}
                </span>
              )}
            </div>

            <p className="mt-4 whitespace-pre-wrap">
              {r.description}
            </p>
          </div>

          {!admin && r.status === "info_requested" && (
            <section className="panel p-4 space-y-3 border-amber2">
              <p className="font-semibold text-amber2">
                {t("ui.infoNeeded")}
              </p>

              <textarea
                className="input min-h-[90px]"
                aria-label={t("ui.yourReply")}
                value={f.reply}
                onChange={e =>
                  setF({ ...f, reply: e.target.value })
                }
              />

              <button
                className="btn btn-accent"
                disabled={!f.reply.trim()}
                onClick={() =>
                  run(
                    () =>
                      api(`${base}/reports/${id}/respond`, {
                        method: "POST",
                        json: { message: f.reply }
                      }),
                    () => setF({ ...f, reply: "" })
                  )
                }
              >
                {t("ui.reply")}
              </button>
            </section>
          )}

          {r.resolution_summary && (
            <section className="panel p-4">
              <h2 className="text-xl font-semibold mb-2">
                {t("ui.resolution")}
              </h2>
              <p className="whitespace-pre-wrap">
                {r.resolution_summary}
              </p>
            </section>
          )}

          <section>
            <h2 className="text-xl font-semibold mb-2">
              {t("ui.priorityWhy")}
            </h2>

            <ul className="text-sm divide-y divide-white/10">
              {r.priority_explanation?.map((p: any) => (
                <li
                  key={p.factor}
                  className="flex justify-between py-1.5"
                >
                  <span>{p.why}</span>
                  <span className="text-lime">+{p.points}</span>
                </li>
              ))}
            </ul>

            <p className="text-xs text-paper/50 mt-2">
              {t("ui.scoreNote", { score: r.priority_score })}{" "}
              {r.priority_override_reason &&
                t("ui.overridden", {
                  reason: r.priority_override_reason
                })}
            </p>
          </section>

          <section>
            <h2 className="text-xl font-semibold mb-2">
              {t("ui.evidence")}
            </h2>

            <Async empty={!data.evidence.length}>
              <div className="space-y-4">
                {data.evidence.map((ev: any) => {
                  const det = detFor(ev.id);

                  return (
                    <div
                      key={ev.id}
                      className="panel p-3 space-y-2"
                    >
                      {ev.kind === "repair" && (
                        <span className="text-xs text-lime font-semibold">
                          {t("ui.repairPhoto")}
                        </span>
                      )}

                      <EvidenceImage
                        path={ev.storage_path}
                        detections={det}
                      />

                      {ev.kind === "issue" && (
                        <p className="text-sm text-paper/70">
                          {data.detections.some(
                            (d: any) => d.evidence_id === ev.id
                          )
                            ? t("ui.detectionsCount", {
                              n: det.length,
                              version: data.detections.find(
                                (d: any) => d.evidence_id === ev.id
                              ).model_version
                            })
                            : t("ui.cvNone")}
                        </p>
                      )}

                      {admin && ev.kind === "issue" && (
                        <button
                          className="btn btn-ghost text-sm"
                          onClick={() => run(() => analyze(true))}
                        >
                          {t("ui.analyze")}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </Async>

            <div className="mt-3 flex flex-wrap gap-2 items-center">
              <input
                ref={upload}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="input !w-auto"
                aria-label={t("ui.addEvidence")}
              />

              <button
                className="btn btn-ghost"
                onClick={() => run(() => addPhoto("issue"))}
              >
                {t("ui.addEvidence")}
              </button>

              {admin && (
                <button
                  className="btn btn-ghost"
                  onClick={() => run(() => addPhoto("repair"))}
                >
                  {t("ui.uploadRepair")}
                </button>
              )}
            </div>
          </section>

          {data.comments.length > 0 && (
            <section>
              <h2 className="text-xl font-semibold mb-2">
                {t("ui.comments")}
              </h2>

              <ul className="space-y-2 text-sm">
                {data.comments.map((c: any) => (
                  <li key={c.id} className="panel p-3">
                    <span className="text-xs text-lime font-semibold">
                      {kindLabel(c.kind)}
                    </span>{" "}
                    <span className="text-xs text-paper/50">
                      {c.created_at.slice(0, 16).replace("T", " ")}
                    </span>

                    <p className="mt-1 whitespace-pre-wrap">
                      {c.body}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section>
            <h2 className="text-xl font-semibold mb-2">
              {t("ui.history")}
            </h2>

            <ol className="text-sm space-y-1">
              {data.history.map((h: any) => (
                <li key={h.id}>
                  <span className="text-paper/50">
                    {h.created_at.slice(0, 16).replace("T", " ")}
                  </span>{" "}
                  → <StatusBadge value={h.to_status} />
                </li>
              ))}
            </ol>
          </section>

          {!admin && (
            <section className="space-y-4">
              {["resolved", "verified"].includes(r.status) && (
                <div className="panel p-4 space-y-2">
                  <label className="block text-sm">
                    {t("ui.reopenReason")}

                    <textarea
                      className="input mt-1"
                      value={f.reopen}
                      onChange={e =>
                        setF({ ...f, reopen: e.target.value })
                      }
                    />
                  </label>

                  <button
                    className="btn btn-ghost"
                    disabled={f.reopen.trim().length < 3}
                    onClick={() =>
                      run(
                        () =>
                          api(`${base}/reports/${id}/reopen`, {
                            method: "POST",
                            json: { reason: f.reopen }
                          }),
                        () => setF({ ...f, reopen: "" })
                      )
                    }
                  >
                    {t("ui.reopen")}
                  </button>
                </div>
              )}

              <button
                className="btn btn-ghost"
                onClick={() =>
                  run(async () =>
                    setAi(
                      await api(`${base}/reports/${id}/explain-status`, {
                        method: "POST",
                        json: { language: locale }
                      })
                    )
                  )
                }
              >
                {t("ui.explainStatus")}
              </button>

              {ai?.explanation && (
                <div className="panel p-3 text-sm space-y-1">
                  <p className="text-xs text-amber2 font-semibold">
                    {t("ui.aiNote")}
                  </p>
                  <p className="whitespace-pre-wrap">
                    {ai.explanation}
                  </p>
                </div>
              )}
            </section>
          )}

          {admin && (
            <section className="space-y-8 border-t border-white/15 pt-6">

              <div className="flex flex-wrap gap-2">
                {STATUSES.map(s => (
                  <button
                    key={s}
                    className="btn btn-ghost text-sm"
                    disabled={statusSaving || r.status === s}
                    onClick={() => changeStatus(s)}
                  >
                    {t(`status.${s}`)}
                  </button>
                ))}
              </div>

              <div className="space-y-2">
                <label className="block text-sm">
                  {t("ui.requestInfo")}

                  <input
                    className="input mt-1"
                    placeholder={t("ui.requestInfoPlaceholder")}
                    value={f.info}
                    onChange={e =>
                      setF({ ...f, info: e.target.value })
                    }
                  />
                </label>

                <button
                  className="btn btn-ghost"
                  disabled={!f.info.trim()}
                  onClick={() =>
                    run(
                      () =>
                        api(`${base}/reports/${id}/request-info`, {
                          method: "POST",
                          json: { message: f.info }
                        }),
                      () => setF({ ...f, info: "" })
                    )
                  }
                >
                  {t("ui.send")}
                </button>
              </div>

              <div className="space-y-2">
                {data.assignments.map((a: any) => (
                  <p key={a.id} className="text-sm">
                    {t("ui.assignee")}: <b>{a.assignees?.name}</b>{" "}
                    <span className="text-paper/50">
                      {a.created_at.slice(0, 10)}
                    </span>
                  </p>
                ))}

                <div className="flex flex-wrap gap-2">
                  <select
                    className="input !w-auto"
                    aria-label={t("ui.assignTo")}
                    value={f.assignee}
                    onChange={e =>
                      setF({ ...f, assignee: e.target.value })
                    }
                  >
                    <option value="">{t("ui.assignTo")}</option>

                    {assignees.data?.map(a => (
                      <option key={a.id} value={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>

                  <button
                    className="btn btn-ghost"
                    disabled={!f.assignee}
                    onClick={() =>
                      run(() =>
                        api(`${base}/reports/${id}/assign`, {
                          method: "POST",
                          json: { assignee_id: f.assignee }
                        })
                      )
                    }
                  >
                    {t("ui.assign")}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 items-end">
                <select
                  className="input !w-auto"
                  aria-label={t("ui.changePriority")}
                  value={f.prio}
                  onChange={e =>
                    setF({ ...f, prio: e.target.value })
                  }
                >
                  {["low", "medium", "high", "critical"].map(p => (
                    <option key={p} value={p}>
                      {t(`priority.${p}`)}
                    </option>
                  ))}
                </select>

                <input
                  className="input !w-64"
                  placeholder={t("ui.reasonForChange")}
                  value={f.reason}
                  onChange={e =>
                    setF({ ...f, reason: e.target.value })
                  }
                />

                <button
                  className="btn btn-ghost"
                  disabled={f.reason.trim().length < 3}
                  onClick={() =>
                    run(
                      () =>
                        api(`${base}/reports/${id}/priority`, {
                          method: "PATCH",
                          json: {
                            priority: f.prio,
                            reason: f.reason
                          }
                        }),
                      () => setF({ ...f, reason: "" })
                    )
                  }
                >
                  {t("ui.changePriority")}
                </button>
              </div>

              <div className="space-y-2">
                <label className="block text-sm font-semibold">
                  {t("ui.resolution")}

                  <textarea
                    className="input mt-1 font-normal"
                    placeholder={t("ui.resolutionPlaceholder")}
                    maxLength={2000}
                    value={f.resolution}
                    onChange={e =>
                      setF({ ...f, resolution: e.target.value })
                    }
                  />
                </label>

                <button
                  className="btn btn-ghost"
                  disabled={!f.resolution.trim()}
                  onClick={() =>
                    run(() =>
                      api(`${base}/reports/${id}/resolution`, {
                        method: "PATCH",
                        json: { summary: f.resolution }
                      })
                    )
                  }
                >
                  {t("ui.saveResolution")}
                </button>
              </div>

              <div>
                <h3 className="font-semibold mb-2">
                  {t("ui.notes")}
                </h3>

                <ul className="text-sm space-y-1 mb-2">
                  {data.notes.map((n: any) => (
                    <li key={n.id}>
                      <span className="text-paper/50">
                        {n.created_at.slice(0, 10)}
                      </span>{" "}
                      {n.note}
                    </li>
                  ))}
                </ul>

                <div className="flex gap-2">
                  <input
                    className="input"
                    placeholder={t("ui.notePlaceholder")}
                    value={f.note}
                    onChange={e =>
                      setF({ ...f, note: e.target.value })
                    }
                  />

                  <button
                    className="btn btn-ghost"
                    disabled={!f.note.trim()}
                    onClick={() =>
                      run(
                        () =>
                          api(`${base}/reports/${id}/notes`, {
                            method: "POST",
                            json: { note: f.note }
                          }),
                        () => setF({ ...f, note: "" })
                      )
                    }
                  >
                    {t("ui.addNote")}
                  </button>
                </div>
              </div>

              <div>
                <div className="flex items-center gap-3 mb-2">
                  <h3 className="font-semibold">
                    {t("ui.duplicates")}
                  </h3>

                  {/* Duplicate analysis is now manual. */}
                  <button
                    className="btn btn-ghost !min-h-[36px] text-sm"
                    onClick={() =>
                      run(() =>
                        api(
                          `${base}/reports/${id}/analyze-duplicates`,
                          { method: "POST" }
                        )
                      )
                    }
                  >
                    {t("ui.findDuplicates")}
                  </button>
                </div>

                {!data.duplicates.length && (
                  <p className="text-sm text-paper/60">
                    {t("ui.noDuplicates")}
                  </p>
                )}

                {data.duplicates.map((c: any) => (
                  <div
                    key={c.id}
                    className="flex flex-wrap items-center gap-3 border-b border-white/10 py-2 text-sm"
                  >
                    <a
                      className="text-signal"
                      href={`/app/reports/${c.other_report_id}`}
                    >
                      {c.other?.title ??
                        c.other_report_id.slice(0, 8)}
                    </a>

                    <span>
                      {t("ui.similarity")} {c.score.toFixed(2)}
                    </span>

                    {c.decision && (
                      <span className="text-lime">
                        {c.decision}
                      </span>
                    )}

                    {(["duplicate", "distinct"] as const).map(d => (
                      <button
                        key={d}
                        className="btn btn-ghost !min-h-[36px] text-xs"
                        onClick={() =>
                          run(() =>
                            api(
                              `${base}/reports/${id}/duplicates/${c.other_report_id}`,
                              {
                                method: "PATCH",
                                json: { decision: d }
                              }
                            )
                          )
                        }
                      >
                        {d === "duplicate"
                          ? t("ui.markDuplicate")
                          : t("ui.markDistinct")}
                      </button>
                    ))}
                  </div>
                ))}
              </div>

              <div>
                <button
                  className="btn btn-ghost"
                  onClick={() =>
                    run(async () =>
                      setAi(
                        await api(`${base}/reports/${id}/summary`, {
                          method: "POST",
                          json: { language: locale }
                        })
                      )
                    )
                  }
                >
                  {t("ui.summarize")}
                </button>

                {ai?.summary && (
                  <div className="panel p-3 mt-2 text-sm space-y-1">
                    <p className="text-xs text-amber2 font-semibold">
                      {t("ui.aiNote")}
                    </p>
                    <p className="whitespace-pre-wrap">
                      {ai.summary}
                    </p>
                  </div>
                )}
              </div>

            </section>
          )}

          {msg && (
            <p role="alert" className="text-amber2 text-sm">
              {msg}
            </p>
          )}

        </div>
      )}
    </Async>
  );
}
