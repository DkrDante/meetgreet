export type MeetingStatus = "uploaded" | "transcribing" | "summarizing" | "done" | "failed";

export interface ActionItem {
  task: string;
  owner: string | null;
  deadline: string | null;
}

export interface MeetingListItem {
  id: string;
  filename: string;
  status: MeetingStatus;
  created_at: string;
}

export interface MeetingDetail extends MeetingListItem {
  failed_stage: string | null;
  failure_reason: string | null;
  transcript: string | null;
  summary: string | null;
  key_decisions: string[] | null;
  action_items: ActionItem[] | null;
  updated_at: string;
}
