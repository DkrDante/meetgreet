import type { MeetingDetail, MeetingListItem } from "./types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

async function parseErrorDetail(response: Response, fallback: string): Promise<string> {
  try {
    const body = await response.json();
    return body.detail ?? fallback;
  } catch {
    return fallback;
  }
}

export async function uploadMeeting(file: File): Promise<{ id: string; status: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/meetings`, { method: "POST", body: formData });
  if (!response.ok) {
    throw new ApiError(await parseErrorDetail(response, "Upload failed"));
  }
  return response.json();
}

export async function listMeetings(): Promise<MeetingListItem[]> {
  const response = await fetch(`${API_BASE_URL}/meetings`);
  if (!response.ok) throw new ApiError(await parseErrorDetail(response, "Failed to load meetings"));
  return response.json();
}

export async function getMeeting(id: string): Promise<MeetingDetail> {
  const response = await fetch(`${API_BASE_URL}/meetings/${id}`);
  if (!response.ok) throw new ApiError(await parseErrorDetail(response, "Failed to load meeting"));
  return response.json();
}

export async function deleteMeeting(id: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/meetings/${id}`, { method: "DELETE" });
  if (!response.ok) throw new ApiError(await parseErrorDetail(response, "Failed to delete meeting"));
}
