import { apiRequest } from "@/lib/api";

export type AttendanceRecord = {
  id: string;
  event_id: string;
  checked_in: boolean;
  checked_out: boolean;
};

export type Notice = {
  id: string;
  title: string;
  message: string;
  read: boolean;
};

export const attendance = () => apiRequest<AttendanceRecord[]>("/api/v1/me/attendance");
export const notifications = () => apiRequest<Notice[]>("/api/v1/me/notifications");
export const markRead = (id: string) => apiRequest<Notice>(`/api/v1/me/notifications/${id}/read`, { method: "POST" });

