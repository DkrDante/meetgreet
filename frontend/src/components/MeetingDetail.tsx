import { useEffect, useState } from "react";
import { getMeeting } from "../api";
import type { MeetingDetail as MeetingDetailType } from "../types";

const POLL_INTERVAL_MS = 3000;
const TERMINAL_STATUSES = new Set(["done", "failed"]);

interface MeetingDetailProps {
  meetingId: string;
}

export function MeetingDetail({ meetingId }: MeetingDetailProps) {
  const [meeting, setMeeting] = useState<MeetingDetailType | null>(null);
  const [tab, setTab] = useState<"summary" | "actions" | "transcript">("summary");

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    async function poll() {
      try {
        const data = await getMeeting(meetingId);
        if (cancelled) return;
        setMeeting(data);
        if (!TERMINAL_STATUSES.has(data.status)) {
          timer = setTimeout(poll, POLL_INTERVAL_MS);
        }
      } catch {
        if (!cancelled) timer = setTimeout(poll, POLL_INTERVAL_MS);
      }
    }

    setMeeting(null);
    setTab("summary");
    poll();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [meetingId]);

  if (!meeting) {
    return <p className="text-slate-400">Loading...</p>;
  }

  if (meeting.status === "failed") {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4">
        <p className="font-medium text-red-800">Processing failed during {meeting.failed_stage}</p>
        <p className="text-sm text-red-700 mt-1">{meeting.failure_reason}</p>
      </div>
    );
  }

  if (meeting.status !== "done") {
    return (
      <div className="flex items-center gap-3 text-slate-600">
        <span className="h-2 w-2 rounded-full bg-amber-500 animate-pulse" />
        <span className="capitalize">{meeting.status}...</span>
      </div>
    );
  }

  return (
    <div>
      <div className="flex gap-2 border-b border-slate-200 mb-4">
        {(["summary", "actions", "transcript"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-2 text-sm font-medium capitalize border-b-2 -mb-px ${
              tab === t ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-500"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "summary" && (
        <div className="space-y-4">
          <p className="text-slate-800 whitespace-pre-wrap">{meeting.summary}</p>
          <div>
            <h3 className="text-sm font-semibold text-slate-500 uppercase mb-2">Key Decisions</h3>
            {meeting.key_decisions && meeting.key_decisions.length > 0 ? (
              <ul className="list-disc list-inside space-y-1 text-slate-700">
                {meeting.key_decisions.map((decision, i) => (
                  <li key={i}>{decision}</li>
                ))}
              </ul>
            ) : (
              <p className="text-slate-400 text-sm">No explicit decisions identified.</p>
            )}
          </div>
        </div>
      )}

      {tab === "actions" && (
        <div>
          {meeting.action_items && meeting.action_items.length > 0 ? (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-slate-500 uppercase text-xs">
                  <th className="py-2">Task</th>
                  <th className="py-2">Owner</th>
                  <th className="py-2">Deadline</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {meeting.action_items.map((item, i) => (
                  <tr key={i}>
                    <td className="py-2 text-slate-800">{item.task}</td>
                    <td className="py-2 text-slate-600">{item.owner ?? "—"}</td>
                    <td className="py-2 text-slate-600">{item.deadline ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-slate-400 text-sm">No action items identified.</p>
          )}
        </div>
      )}

      {tab === "transcript" && (
        <p className="text-slate-700 whitespace-pre-wrap text-sm leading-relaxed">{meeting.transcript}</p>
      )}
    </div>
  );
}
