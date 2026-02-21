/**
 * API client with offline detection
 */

import axios, { AxiosInstance, AxiosError } from 'axios';
import Constants from 'expo-constants';
import type {
  Building,
  BuildingHeatmap,
  Briefing,
  DispatchTaskListResponse,
  DispatchTask,
  Inspection,
  InspectionDetail,
  NextPriorityResponse,
  PaginatedResponse,
  Ticket,
  TicketDetail,
} from '@/types';

// Simple in-memory storage fallback (MMKV is initialized lazily at runtime)
let cachedApiUrl: string | null = null;

function getStoredApiUrl(): string | null {
  try {
    const { MMKV } = require('react-native-mmkv');
    const storage = new MMKV({ id: 'api-storage' });
    return storage.getString('api_url') ?? null;
  } catch {
    return cachedApiUrl;
  }
}

function setStoredApiUrl(url: string): void {
  try {
    const { MMKV } = require('react-native-mmkv');
    const storage = new MMKV({ id: 'api-storage' });
    storage.set('api_url', url);
  } catch {
    cachedApiUrl = url;
  }
}

// Default API URL — reads from app.config.ts extra, falls back to localhost
const DEFAULT_API_URL = Constants.expoConfig?.extra?.apiUrl || 'http://localhost:8000/api/v1';

export interface DiscoverResponse {
  sso: boolean;
  organization_name?: string;
  auth0_org_id?: string;
}

export interface MeResponse {
  user_id: string;
  email: string;
  name: string | null;
  role: string;
  org_id: string;
  org_name: string;
  inspector_id: string | null;
  tenant_status?: string;
  is_platform_user?: boolean;
}

class APIClient {
  private client: AxiosInstance;
  private isOnline: boolean = true;

  constructor() {
    const baseURL = getStoredApiUrl() || DEFAULT_API_URL;

    this.client = axios.create({
      baseURL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Response interceptor for offline detection
    this.client.interceptors.response.use(
      (response) => {
        this.isOnline = true;
        return response;
      },
      (error: AxiosError) => {
        if (!error.response) {
          // Network error - likely offline
          this.isOnline = false;
        }
        return Promise.reject(error);
      }
    );

    // Request interceptor for auth token
    this.client.interceptors.request.use(
      async (config) => {
        try {
          const { Platform } = require('react-native');
          let token: string | null = null;
          if (Platform.OS === 'web') {
            token = localStorage.getItem('auth_access_token');
          } else {
            const SecureStore = require('expo-secure-store');
            token = await SecureStore.getItemAsync('auth_access_token');
          }
          if (token) {
            config.headers.Authorization = `Bearer ${token}`;
          }
        } catch {
          // Storage not available (e.g., during tests)
        }
        return config;
      },
      (error) => Promise.reject(error)
    );
  }

  setBaseURL(url: string): void {
    this.client.defaults.baseURL = url;
    setStoredApiUrl(url);
  }

  getIsOnline(): boolean {
    return this.isOnline;
  }

  getBaseURL(): string {
    return this.client.defaults.baseURL || DEFAULT_API_URL;
  }

  // Auth / Tenant Discovery (unauthenticated)
  async discover(email: string): Promise<DiscoverResponse> {
    const baseURL = this.client.defaults.baseURL || DEFAULT_API_URL;
    const response = await axios.post<DiscoverResponse>(
      `${baseURL}/auth/discover`,
      { email },
      {
        timeout: 30000,
        headers: { 'Content-Type': 'application/json' },
      }
    );
    return response.data;
  }

  // Current user profile
  async getMe(): Promise<MeResponse> {
    const response = await this.client.get('/auth/me');
    return response.data;
  }

  // Buildings
  async getBuildings(page = 1, pageSize = 50): Promise<PaginatedResponse<Building>> {
    const response = await this.client.get('/buildings', {
      params: { page, page_size: pageSize },
    });
    return response.data;
  }

  async getBuilding(id: string): Promise<Building> {
    const response = await this.client.get(`/buildings/${id}`);
    return response.data;
  }

  async getBuildingHeatmap(id: string): Promise<BuildingHeatmap> {
    const response = await this.client.get(`/buildings/${id}/heatmap`);
    return response.data;
  }

  // Tickets
  async getTickets(params?: {
    building_id?: string;
    category?: string;
    is_ghost?: boolean;
    status?: string;
    unit_id?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<Ticket>> {
    const response = await this.client.get('/tickets', { params });
    return response.data;
  }

  async getTicket(id: string): Promise<TicketDetail> {
    const response = await this.client.get(`/tickets/${id}`);
    return response.data;
  }

  async updateTicketStatus(id: string, status: string): Promise<Ticket> {
    const response = await this.client.patch(`/tickets/${id}/status`, null, {
      params: { status },
    });
    return response.data;
  }

  // Briefing
  async getBuildingPriorities(buildingId: string, limit = 3): Promise<Briefing> {
    const response = await this.client.get(`/briefing/${buildingId}/priorities`, {
      params: { limit },
    });
    return response.data;
  }

  async toggleHumanFlag(
    buildingId: string,
    ticketId: string,
    flagged: boolean
  ): Promise<{ ticket_id: string; human_flagged: boolean; message: string }> {
    const response = await this.client.patch(
      `/briefing/${buildingId}/tickets/${ticketId}/flag`,
      null,
      { params: { flagged } }
    );
    return response.data;
  }

  async getNextPriority(
    buildingId: string,
    excludeTicketId?: string
  ): Promise<NextPriorityResponse> {
    const response = await this.client.get(`/briefing/${buildingId}/next-priority`, {
      params: excludeTicketId ? { exclude_ticket_id: excludeTicketId } : undefined,
    });
    return response.data;
  }

  // Inspections
  async getInspections(params?: {
    ticket_id?: string;
    inspector_id?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<Inspection>> {
    const response = await this.client.get('/inspections', { params });
    return response.data;
  }

  async getInspection(id: string): Promise<InspectionDetail> {
    const response = await this.client.get(`/inspections/${id}`);
    return response.data;
  }

  async getTicketInspections(
    ticketId: string,
    page = 1,
    pageSize = 50
  ): Promise<PaginatedResponse<Inspection>> {
    const response = await this.client.get(`/inspections/ticket/${ticketId}`, {
      params: { page, page_size: pageSize },
    });
    return response.data;
  }

  async createInspection(
    data: FormData
  ): Promise<{ inspection: Inspection; uploaded_photos: number; message: string }> {
    const response = await this.client.post('/inspections', data, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  async createInspectionJson(data: {
    ticket_id: string;
    inspector_id?: string;
    metadata?: Record<string, unknown>;
    notes?: string;
    latitude?: number;
    longitude?: number;
    geotag_accuracy?: number;
  }): Promise<Inspection> {
    const response = await this.client.post('/inspections/json', data);
    return response.data;
  }

  async addPhotosToInspection(
    inspectionId: string,
    photos: FormData
  ): Promise<Inspection> {
    const response = await this.client.post(`/inspections/${inspectionId}/photos`, photos, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  // Push Notifications
  async registerPushToken(token: string): Promise<void> {
    await this.client.post('/notifications/push-token', { token });
  }

  // Dispatch Tasks
  async getDispatchedTasks(inspectorId: string): Promise<DispatchTaskListResponse> {
    const response = await this.client.get('/dispatch/tasks', {
      params: {
        assigned_to: inspectorId,
        status: ['pending', 'acknowledged'],
      },
    });
    return response.data;
  }

  async acknowledgeTask(taskId: string): Promise<DispatchTask> {
    const response = await this.client.patch(`/dispatch/tasks/${taskId}/acknowledge`);
    return response.data;
  }

  async updateTaskStatus(taskId: string, status: string): Promise<DispatchTask> {
    const response = await this.client.patch(`/dispatch/tasks/${taskId}/status`, { status });
    return response.data;
  }

  // Health check
  async healthCheck(): Promise<{ status: string; database: string }> {
    const response = await this.client.get('/health');
    return response.data;
  }
}

// Singleton instance
export const apiClient = new APIClient();

export default apiClient;
