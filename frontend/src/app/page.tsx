"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle, Clock, FileX, TrendingUp, Database } from "lucide-react";
import { InvoiceCard } from "@/components/InvoiceCard";
import { ReviewModal } from "@/components/ReviewModal";
import { api } from "@/lib/api";
import type { Invoice, InvoiceStatus } from "@/types";

const TABS: { label: string; value: InvoiceStatus | "all" }[] = [
  { label: "All", value: "all" },
  { label: "Pending Review", value: "pending" },
  { label: "Approved", value: "approved" },
  { label: "Exported", value: "exported" },
  { label: "Failed", value: "failed" },
];

export default function DashboardPage() {
  const [activeTab, setActiveTab] = useState<InvoiceStatus | "all">("all");
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);

  const { data: stats } = useQuery({
    queryKey: ["stats"],
    queryFn: api.invoices.stats,
    refetchInterval: 30_000,
  });

  const { data: invoices = [], isLoading } = useQuery({
    queryKey: ["invoices", activeTab],
    queryFn: () => api.invoices.list(activeTab === "all" ? undefined : activeTab),
    refetchInterval: 15_000,
  });

  const { data: selectedFull } = useQuery({
    queryKey: ["invoice", selectedInvoice?.id],
    queryFn: () => api.invoices.get(selectedInvoice!.id),
    enabled: !!selectedInvoice,
  });

  return (
    <>
      {/* Stats bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
        <StatCard
          icon={<Clock className="w-5 h-5 text-amber-500" />}
          label="Pending Review"
          value={stats?.pending_review ?? "—"}
          bg="bg-amber-50"
        />
        <StatCard
          icon={<CheckCircle className="w-5 h-5 text-green-500" />}
          label="Approved"
          value={stats?.by_status?.approved ?? "—"}
          bg="bg-green-50"
        />
        <StatCard
          icon={<TrendingUp className="w-5 h-5 text-blue-500" />}
          label="Approved Value"
          value={stats ? `₹${(stats.approved_value / 1000).toFixed(1)}K` : "—"}
          bg="bg-blue-50"
        />
        <StatCard
          icon={<FileX className="w-5 h-5 text-red-400" />}
          label="Failed Parsing"
          value={stats?.by_status?.failed ?? "—"}
          bg="bg-red-50"
        />
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 bg-gray-100 rounded-xl p-1 mb-6">
        {TABS.map((tab) => (
          <button
            key={tab.value}
            onClick={() => setActiveTab(tab.value)}
            className={`flex-1 py-1.5 text-sm rounded-lg font-medium transition-all ${
              activeTab === tab.value
                ? "bg-white text-gray-900 shadow-sm"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            {tab.label}
            {tab.value === "pending" && stats?.pending_review ? (
              <span className="ml-1.5 bg-amber-400 text-white text-xs rounded-full px-1.5 py-0.5">
                {stats.pending_review}
              </span>
            ) : null}
          </button>
        ))}
      </div>

      {/* Invoice list */}
      {isLoading ? (
        <div className="space-y-3">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-20 bg-white rounded-xl border border-gray-100 animate-pulse" />
          ))}
        </div>
      ) : invoices.length === 0 ? (
        <EmptyState tab={activeTab} />
      ) : (
        <div className="space-y-3">
          {invoices.map((inv) => (
            <InvoiceCard
              key={inv.id}
              invoice={inv}
              onClick={() => setSelectedInvoice(inv)}
            />
          ))}
        </div>
      )}

      {/* Review modal */}
      {selectedInvoice && selectedFull && (
        <ReviewModal invoice={selectedFull} onClose={() => setSelectedInvoice(null)} />
      )}
    </>
  );
}

function StatCard({
  icon, label, value, bg,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  bg: string;
}) {
  return (
    <div className={`${bg} rounded-xl p-4 border border-white`}>
      <div className="flex items-center gap-2 mb-2">{icon}<span className="text-xs text-gray-500">{label}</span></div>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
    </div>
  );
}

function EmptyState({ tab }: { tab: string }) {
  const messages: Record<string, string> = {
    all: "No invoices yet. WhatsApp images from your clients will appear here.",
    pending: "Nothing pending review. You're all caught up!",
    approved: "No approved invoices yet.",
    exported: "No exports yet.",
    failed: "No failed invoices.",
  };
  return (
    <div className="text-center py-16 text-gray-400">
      <Database className="w-10 h-10 mx-auto mb-3 opacity-30" />
      <p className="text-sm">{messages[tab] ?? "No invoices."}</p>
    </div>
  );
}
