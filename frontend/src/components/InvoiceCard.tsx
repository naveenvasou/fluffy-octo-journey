"use client";
import { formatDistanceToNow } from "date-fns";
import { AlertTriangle, FileText, IndianRupee, Phone } from "lucide-react";
import { StatusBadge } from "./StatusBadge";
import type { Invoice } from "@/types";

interface Props {
  invoice: Invoice;
  onClick: () => void;
}

const docTypeLabel: Record<string, string> = {
  purchase_invoice: "Purchase Invoice",
  sales_invoice: "Sales Invoice",
  delivery_challan: "Delivery Challan",
  credit_note: "Credit Note",
  debit_note: "Debit Note",
  receipt: "Receipt",
  unknown: "Document",
};

export function InvoiceCard({ invoice, onClick }: Props) {
  return (
    <div
      onClick={onClick}
      className="bg-white rounded-xl border border-gray-200 p-4 hover:border-blue-300 hover:shadow-sm cursor-pointer transition-all group"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 min-w-0">
          <div className="p-2 rounded-lg bg-gray-50 group-hover:bg-blue-50 transition-colors shrink-0">
            <FileText className="w-4 h-4 text-gray-400 group-hover:text-blue-500" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium text-gray-900 truncate">
              {invoice.party_name ?? "Unknown Party"}
            </p>
            <p className="text-xs text-gray-500 truncate">
              {docTypeLabel[invoice.document_type]} · {invoice.invoice_number ?? "No number"}
            </p>
          </div>
        </div>
        <StatusBadge status={invoice.status} />
      </div>

      <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
        <div className="flex items-center gap-3">
          {invoice.total_amount != null && (
            <span className="flex items-center gap-0.5 font-medium text-gray-700">
              <IndianRupee className="w-3 h-3" />
              {invoice.total_amount.toLocaleString("en-IN")}
            </span>
          )}
          {invoice.invoice_date && (
            <span>{invoice.invoice_date}</span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {invoice.needs_attention && (
            <span className="flex items-center gap-1 text-amber-600">
              <AlertTriangle className="w-3 h-3" />
              {invoice.unmatched_items} unmatched
            </span>
          )}
          <span className="flex items-center gap-1">
            <Phone className="w-3 h-3" />
            {invoice.whatsapp_from ?? "—"}
          </span>
          <span>{formatDistanceToNow(new Date(invoice.created_at), { addSuffix: true })}</span>
        </div>
      </div>
    </div>
  );
}
