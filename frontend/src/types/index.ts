export type InvoiceStatus =
  | "pending"
  | "reviewing"
  | "approved"
  | "exported"
  | "rejected"
  | "failed";

export type DocumentType =
  | "purchase_invoice"
  | "sales_invoice"
  | "delivery_challan"
  | "credit_note"
  | "debit_note"
  | "receipt"
  | "unknown";

export interface LineItem {
  id: number;
  invoice_id: number;
  raw_description: string;
  matched_item_name: string | null;
  matched_item_id: string | null;
  match_confidence: number | null;
  hsn_code: string | null;
  quantity: number | null;
  unit: string | null;
  rate: number | null;
  amount: number | null;
  cgst_rate: number | null;
  cgst_amount: number | null;
  sgst_rate: number | null;
  sgst_amount: number | null;
  igst_rate: number | null;
  igst_amount: number | null;
  needs_review: boolean;
}

export interface Invoice {
  id: number;
  created_at: string;
  updated_at: string;
  whatsapp_from: string | null;
  ca_id: string;
  status: InvoiceStatus;
  document_type: DocumentType;
  invoice_number: string | null;
  invoice_date: string | null;
  party_name: string | null;
  party_gstin: string | null;
  party_ledger_name: string | null;
  party_match_confidence: number | null;
  subtotal: number | null;
  total_cgst: number | null;
  total_sgst: number | null;
  total_igst: number | null;
  total_amount: number | null;
  narration: string | null;
  ca_notes: string | null;
  line_items?: LineItem[];
  // Computed fields from list endpoint
  line_item_count?: number;
  unmatched_items?: number;
  needs_attention?: boolean;
}

export interface DashboardStats {
  total: number;
  by_status: Record<InvoiceStatus, number>;
  approved_value: number;
  pending_review: number;
}

export interface MasterStats {
  stock_items: number;
  ledgers: number;
  last_synced: string | null;
}
