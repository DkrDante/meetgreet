import type { MeetingListItem, MeetingStatus } from "../types";

const STATUS_STYLES: Record<MeetingStatus, string> = {
  uploaded: "bg-slate-100 text-slate-700",
  transcribing: "bg-amber-100 text-amber-700",
  summarizing: "bg-amber-100 text-amber-700",
  done: "bg-emerald-100 text-emerald-700",
  failed: "bg-red-100 text-red-700",
};

interface MeetingListProps {
  meetings: MeetingListItem[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function MeetingList({ meetings, selectedId, onSelect }: MeetingListProps) {
  if (meetings.length === 0) {
    return <p className="text-slate-400 text-sm p-4">No meetings uploaded yet.</p>;
  }

  return (
    <ul className="divide-y divide-slate-100">
      {meetings.map((meeting) => (
        <li key={meeting.id}>
          <button
            onClick={() => onSelect(meeting.id)}
            className={`w-full text-left px-4 py-3 flex items-center justify-between hover:bg-slate-50 ${
              selectedId === meeting.id ? "bg-slate-50" : ""
            }`}
          >
            <span className="truncate text-slate-800">{meeting.filename}</span>
            <span className={`text-xs px-2 py-1 rounded-full font-medium ${STATUS_STYLES[meeting.status]}`}>
              {meeting.status}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
