"use client";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { X, Check, XCircle, Download, AlertTriangle, ChevronDown } from "lucide-react";
import { ConfidencePill } from "./ConfidencePill";
import { StatusBadge } from "./StatusBadge";
import { api } from "@/lib/api";
import type { Invoice, LineItem } from "@/types";

interface Props {
  invoice: Invoice;
  onClose: () => void;
}

export function ReviewModal({ invoice, onClose }: Props) {
  const qc = useQueryClient();
  const [lineItems, setLineItems] = useState<LineItem[]>(invoice.line_items ?? []);
  const [partyLedger, setPartyLedger] = useState(invoice.party_ledger_name ?? "");
  const [notes, setNotes] = useState(invoice.ca_notes ?? "");
  const [showRaw, setShowRaw] = useState(false);

  const reviewMutation = useMutation({
    mutationFn: (status: "approved" | "rejected") =>
      api.invoices.review(invoice.id, {
        status,
        ca_notes: notes,
        party_ledger_name: partyLedger,
        line_items: lineItems.map((li) => ({ ...li })),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["invoices"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
      onClose();
    },
  });

  const updateLineItem = (index: number, field: keyof LineItem, value: string | number) => {
    setLineItems((prev) => {
      const next = [...prev];
      next[index] = { ...next[index], [field]: value, needs_review: false };
      return next;
    });
  };

  const unmatched = lineItems.filter((li) => li.needs_review || !li.matched_item_name).length;

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div
        className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] overflow-hidden flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-semibold text-gray-900">
                {invoice.party_name ?? "Unknown Party"}
              </h2>
              <StatusBadge status={invoice.status} />
            </div>
            <p className="text-sm text-gray-500 mt-0.5">
              {invoice.invoice_number && `#${invoice.invoice_number} · `}
              {invoice.invoice_date ?? "Date unknown"}
              {invoice.party_gstin && ` · GSTIN: ${invoice.party_gstin}`}
            </p>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg transition-colors">
            <X className="w-5 h-5 text-gray-500" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-5">
          {/* Amounts summary */}
          <div className="grid grid-cols-4 gap-3">
            {[
              { label: "Subtotal", value: invoice.subtotal },
              { label: "CGST", value: invoice.total_cgst },
              { label: "SGST", value: invoice.total_sgst },
              { label: "Total", value: invoice.total_amount, bold: true },
            ].map(({ label, value, bold }) => (
              <div key={label} className="bg-gray-50 rounded-lg p-3">
                <p className="text-xs text-gray-500">{label}</p>
                <p className={`text-sm mt-0.5 ${bold ? "font-bold text-gray-900" : "text-gray-700"}`}>
                  {value != null ? `₹${value.toLocaleString("en-IN")}` : "—"}
                </p>
              </div>
            ))}
          </div>

          {/* Party ledger */}
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Party Ledger in Tally
              <ConfidencePill value={invoice.party_match_confidence} />
            </label>
            <input
              type="text"
              value={partyLedger}
              onChange={(e) => setPartyLedger(e.target.value)}
              placeholder="e.g. ABC Enterprises (Creditor)"
              className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none"
            />
          </div>

          {/* Line items */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-medium text-gray-900">
                Line Items ({lineItems.length})
              </h3>
              {unmatched > 0 && (
                <span className="flex items-center gap-1 text-xs text-amber-600">
                  <AlertTriangle className="w-3 h-3" />
                  {unmatched} need review
                </span>
              )}
            </div>

            <div className="space-y-2">
              {lineItems.map((item, i) => (
                <div
                  key={item.id ?? i}
                  className={`rounded-lg border p-3 ${
                    item.needs_review || !item.matched_item_name
                      ? "border-amber-200 bg-amber-50"
                      : "border-gray-100 bg-gray-50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div className="min-w-0">
                      <p className="text-xs text-gray-500">Raw description</p>
                      <p className="text-sm text-gray-700 font-mono">{item.raw_description}</p>
                    </div>
                    <ConfidencePill value={item.match_confidence} />
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="text-xs text-gray-500">Tally Item Name</label>
                      <input
                        type="text"
                        value={item.matched_item_name ?? ""}
                        onChange={(e) => updateLineItem(i, "matched_item_name", e.target.value)}
                        placeholder="Type or select Tally item..."
                        className="w-full border border-gray-200 rounded px-2 py-1 text-sm mt-0.5 focus:ring-1 focus:ring-blue-500 outline-none"
                      />
                    </div>
                    <div className="grid grid-cols-3 gap-1">
                      <div>
                        <label className="text-xs text-gray-500">Qty</label>
                        <input
                          type="number"
                          value={item.quantity ?? ""}
                          onChange={(e) => updateLineItem(i, "quantity", parseFloat(e.target.value))}
                          className="w-full border border-gray-200 rounded px-2 py-1 text-sm mt-0.5 focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-500">Unit</label>
                        <input
                          type="text"
                          value={item.unit ?? ""}
                          onChange={(e) => updateLineItem(i, "unit", e.target.value)}
                          className="w-full border border-gray-200 rounded px-2 py-1 text-sm mt-0.5 focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-gray-500">Amount</label>
                        <input
                          type="number"
                          value={item.amount ?? ""}
                          onChange={(e) => updateLineItem(i, "amount", parseFloat(e.target.value))}
                          className="w-full border border-gray-200 rounded px-2 py-1 text-sm mt-0.5 focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* CA Notes */}
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">Notes (optional)</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={2}
              placeholder="Any notes for this invoice..."
              className="w-full border border-gray-200 rounded-lg px-3 py-2 text-sm resize-none focus:ring-2 focus:ring-blue-500 outline-none"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-6 py-4 border-t border-gray-100 bg-gray-50">
          <button
            onClick={() => api.export.downloadXml(invoice.id)}
            className="flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-900 transition-colors"
          >
            <Download className="w-4 h-4" />
            Download XML
          </button>

          <div className="flex items-center gap-3">
            <button
              onClick={() => reviewMutation.mutate("rejected")}
              disabled={reviewMutation.isPending}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg border border-red-200 text-red-600 hover:bg-red-50 text-sm font-medium transition-colors disabled:opacity-50"
            >
              <XCircle className="w-4 h-4" />
              Reject
            </button>
            <button
              onClick={() => reviewMutation.mutate("approved")}
              disabled={reviewMutation.isPending}
              className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 text-sm font-medium transition-colors disabled:opacity-50"
            >
              <Check className="w-4 h-4" />
              Approve & Export
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
