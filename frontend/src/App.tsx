import { useCallback, useEffect, useState } from "react";
import { UploadForm } from "./components/UploadForm";
import { MeetingList } from "./components/MeetingList";
import { MeetingDetail } from "./components/MeetingDetail";
import { listMeetings } from "./api";
import type { MeetingListItem } from "./types";

export default function App() {
  const [meetings, setMeetings] = useState<MeetingListItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [listError, setListError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const data = await listMeetings();
      setMeetings(data);
      setListError(null);
    } catch {
      setListError("Couldn't reach the backend — retrying...");
    }
  }, []);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 5000);
    return () => clearInterval(interval);
  }, [refresh]);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 px-6 py-4">
        <h1 className="text-xl font-semibold text-slate-900">AI Meeting Summarizer</h1>
      </header>

      <main className="max-w-5xl mx-auto p-6 grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-1 space-y-6">
          <UploadForm
            onUploaded={(id) => {
              refresh();
              setSelectedId(id);
            }}
          />
          {listError && <p className="text-sm text-red-600">{listError}</p>}
          <div className="bg-white rounded-xl border border-slate-200">
            <MeetingList meetings={meetings} selectedId={selectedId} onSelect={setSelectedId} />
          </div>
        </div>

        <div className="md:col-span-2 bg-white rounded-xl border border-slate-200 p-6">
          {selectedId ? (
            <MeetingDetail meetingId={selectedId} />
          ) : (
            <p className="text-slate-400">Select or upload a meeting to see its results.</p>
          )}
        </div>
      </main>
    </div>
  );
}
