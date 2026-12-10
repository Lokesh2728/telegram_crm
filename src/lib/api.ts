import axios from "axios";
import type { ApiResponse } from "../types/api";

export const apiClient = axios.create({
  baseURL: "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 45000,
});

// Response unwrapper & error handler
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const errorData = error.response?.data;
    if (errorData?.error_code === "FLOOD_WAIT") {
      // Dispatched to global event
      window.dispatchEvent(
        new CustomEvent("telegram_flood_wait", {
          detail: { message: errorData.message },
        })
      );
    }
    return Promise.reject(error);
  }
);

// Generic API caller helper
export async function fetchApi<T>(url: string, options?: any): Promise<T> {
  const resp = await apiClient.get<ApiResponse<T>>(url, options);
  return resp.data.data;
}

export async function postApi<T>(url: string, data?: any, options?: any): Promise<T> {
  const resp = await apiClient.post<ApiResponse<T>>(url, data, options);
  return resp.data.data;
}

export async function patchApi<T>(url: string, data?: any, options?: any): Promise<T> {
  const resp = await apiClient.patch<ApiResponse<T>>(url, data, options);
  return resp.data.data;
}


export async function deleteApi<T>(url: string, options?: any): Promise<T> {
  const resp = await apiClient.delete<ApiResponse<T>>(url, options);
  return resp.data.data;
}
