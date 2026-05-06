import axios from "axios";
import type { Invoice, DashboardStats, MasterStats, InvoiceStatus } from "@/types";

const BASE = "/api/v1";
const CA_ID = "default_ca"; // TODO: from auth context

export const api = {
  invoices: {
    list: async (status?: InvoiceStatus): Promise<Invoice[]> => {
      const params: Record<string, string> = { ca_id: CA_ID };
      if (status) params.status = status;
      const { data } = await axios.get(`${BASE}/invoices/`, { params });
      return data;
    },

    get: async (id: number): Promise<Invoice> => {
      const { data } = await axios.get(`${BASE}/invoices/${id}`);
      return data;
    },

    review: async (
      id: number,
      payload: {
        status: InvoiceStatus;
        ca_notes?: string;
        party_ledger_name?: string;
        line_items?: Partial<Invoice["line_items"]>;
      }
    ) => {
      const { data } = await axios.patch(`${BASE}/invoices/${id}/review`, payload);
      return data;
    },

    stats: async (): Promise<DashboardStats> => {
      const { data } = await axios.get(`${BASE}/invoices/stats/summary`, {
        params: { ca_id: CA_ID },
      });
      return data;
    },
  },

  masters: {
    stats: async (): Promise<MasterStats> => {
      const { data } = await axios.get(`${BASE}/masters/stats`, {
        params: { ca_id: CA_ID },
      });
      return data;
    },

    uploadFile: async (file: File, masterType: "stock_item" | "ledger") => {
      const form = new FormData();
      form.append("file", file);
      const { data } = await axios.post(`${BASE}/masters/upload`, form, {
        params: { ca_id: CA_ID, master_type: masterType },
      });
      return data;
    },

    reset: async (masterType?: string) => {
      const params: Record<string, string> = { ca_id: CA_ID };
      if (masterType) params.master_type = masterType;
      const { data } = await axios.delete(`${BASE}/masters/reset`, { params });
      return data;
    },
  },

  export: {
    downloadXml: (invoiceId: number) => {
      window.open(`${BASE}/export/${invoiceId}/xml?ca_id=${CA_ID}`, "_blank");
    },

    pushToTally: async (invoiceId: number) => {
      const { data } = await axios.post(`${BASE}/export/${invoiceId}/push-to-tally`);
      return data;
    },
  },
};
