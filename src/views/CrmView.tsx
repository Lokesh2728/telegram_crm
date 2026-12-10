import React, { useEffect, useState, useCallback } from "react";
import { TableSkeleton } from "../components/common/Skeleton";
import {
  Users,
  Search,
  Send,
  Tag,
  FileText,
  User,
  Clock,
  Sparkles,
  RefreshCw,
  X,
  CheckCircle,
  UserPlus,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi, patchApi } from "../lib/api";
import { formatIST, formatISTDate } from "../lib/dateUtils";
import { TablePagination } from "../components/common/TablePagination";
import { DateRangePicker, type DateRangeValue } from "../components/common/DateRangePicker";
import type { CrmContactItem, CrmOutreachMessageItem } from "../types/api";

export const CrmView: React.FC = () => {
  const { showToast, selectedChannelId } = useApp();
  const [dateRange, setDateRange] = useState<DateRangeValue | null>(null);
  const [contacts, setContacts] = useState<CrmContactItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [importingLeads, setImportingLeads] = useState(false);
  const [stageFilter, setStageFilter] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");

  // Pagination state (default 20, dynamic)
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  // Slide-over contact detail state
  const [activeContact, setActiveContact] = useState<CrmContactItem | null>(null);
  const [messages, setMessages] = useState<CrmOutreachMessageItem[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [outreachText, setOutreachText] = useState("");
  const [sendingMessage, setSendingMessage] = useState(false);

  // Editable fields in drawer
  const [editNotes, setEditNotes] = useState("");
  const [editTags, setEditTags] = useState("");
  const [editStage, setEditStage] = useState<string>("lead");
  const [savingDetails, setSavingDetails] = useState(false);

  const loadContacts = useCallback(async () => {
    setLoading(true);
    try {
      let url = `/crm/contacts?page=${page}&page_size=${pageSize}`;
      if (stageFilter !== "all") {
        url += `&stage=${stageFilter}`;
      }
      if (searchQuery.trim()) {
        url += `&search=${encodeURIComponent(searchQuery.trim())}`;
      }
      if (selectedChannelId !== null) {
        url += `&channel_id=${selectedChannelId}`;
      }
      if (dateRange?.start && dateRange?.end) {
        url += `&start_date=${encodeURIComponent(dateRange.start)}&end_date=${encodeURIComponent(dateRange.end)}`;
      }
      const res = await fetchApi<any>(url);
      const items = Array.isArray(res) ? res : res?.items || [];
      const totalCount = res?.total ?? (res?.pagination?.total ?? items.length);
      const pagesCount = res?.total_pages ?? (res?.pagination?.total_pages ?? Math.max(1, Math.ceil(totalCount / pageSize)));
      setContacts(items);
      setTotal(totalCount);
      setTotalPages(pagesCount);
    } catch (err: any) {
      showToast(err?.message || "Failed to load CRM contacts", "error");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, stageFilter, searchQuery, selectedChannelId, dateRange, showToast]);

  useEffect(() => {
    loadContacts();
  }, [loadContacts]);

  // Open drawer and load contact's outreach messages
  const handleSelectContact = async (contact: CrmContactItem) => {
    setActiveContact(contact);
    setEditNotes(contact.notes || "");
    setEditTags(contact.tags?.join(", ") || "");
    setEditStage(contact.lifecycle_stage);
    setOutreachText("");

    setLoadingMessages(true);
    try {
      const msgs = await fetchApi<any>(`/crm/contacts/${contact.id}/messages`);
      const items = Array.isArray(msgs) ? msgs : msgs?.items || [];
      setMessages(items);
    } catch (err: any) {
      console.warn("Could not load contact messages:", err);
    } finally {
      setLoadingMessages(false);
    }
  };

  // Send Direct Telegram DM
  const handleSendMessage = async () => {
    if (!activeContact || !outreachText.trim()) return;
    setSendingMessage(true);
    try {
      await postApi<any>(`/crm/contacts/${activeContact.id}/messages`, {
        message_text: outreachText.trim(),
      });
      showToast("Telegram message delivered successfully", "success");
      setOutreachText("");
      // Refresh messages
      const msgs = await fetchApi<any>(
        `/crm/contacts/${activeContact.id}/messages`
      );
      const items = Array.isArray(msgs) ? msgs : msgs?.items || [];
      setMessages(items);
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to send Telegram message", "error");
    } finally {
      setSendingMessage(false);
    }
  };

  // Save notes, tags, and lifecycle stage
  const handleSaveContactDetails = async () => {
    if (!activeContact) return;
    setSavingDetails(true);
    try {
      const updatedTags = editTags
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);

      const res = await patchApi<CrmContactItem>(`/crm/contacts/${activeContact.id}`, {
        notes: editNotes,
        tags: updatedTags,
        lifecycle_stage: editStage,
      });

      setActiveContact(res);
      showToast("Contact profile updated", "success");
      loadContacts();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to update contact", "error");
    } finally {
      setSavingDetails(false);
    }
  };

  const handleImportLeads = async () => {
    setImportingLeads(true);
    try {
      const chId = selectedChannelId || 1;
      const res = await postApi<any>(`/crm/contacts/import-from-requests?channel_id=${chId}`);
      showToast(res?.message || `Imported ${res?.total_imported || 0} leads into CRM`, "success");
      await loadContacts();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to import leads", "error");
    } finally {
      setImportingLeads(false);
    }
  };

  const filteredContacts = contacts;

  return (
    <div className="space-y-4 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">CRM Contacts Hub</h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Manage lead lifecycles, attribution source links, and execute direct MTProto 1-on-1 outreach
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleImportLeads}
            disabled={importingLeads}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold rounded transition-colors disabled:opacity-50"
            title="Import all pending and approved join requesters into CRM"
          >
            <UserPlus className="w-3.5 h-3.5 text-zinc-950" />
            <span>{importingLeads ? "Importing Leads..." : "Import Leads from Requests"}</span>
          </button>
          <button
            onClick={loadContacts}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono bg-zinc-900 hover:bg-zinc-800 text-zinc-300 border border-zinc-800 rounded transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-zinc-900/50 p-2.5 rounded border border-zinc-800">
        <div className="flex items-center gap-1.5 flex-wrap">
          {["all", "lead", "join_requested", "member", "vip", "churned", "banned"].map((st) => (
            <button
              key={st}
              onClick={() => {
                setStageFilter(st);
                setPage(1);
              }}
              className={`px-2.5 py-1 text-xs font-mono uppercase rounded transition-colors ${
                stageFilter === st
                  ? "bg-zinc-800 text-zinc-100 font-semibold border border-zinc-700"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {st}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Local Date Range Picker */}
          <div className="w-56 sm:w-64">
            <DateRangePicker
              value={dateRange}
              onChange={(range) => {
                setDateRange(range as DateRangeValue | null);
                setPage(1);
              }}
              placeholder="Filter by lead date"
            />
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-zinc-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search contacts..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setPage(1);
              }}
              className="bg-zinc-900 border border-zinc-800 text-zinc-200 text-xs rounded pl-8 pr-3 py-1.5 w-60 focus:outline-none focus:border-zinc-600 font-mono placeholder:text-zinc-400"
            />
          </div>
        </div>
      </div>

      {/* Contacts Table */}
      <div className="bg-zinc-900/30 border border-zinc-800 rounded overflow-hidden">
        <table className="w-full text-left text-xs font-mono">
          <thead className="bg-zinc-900/80 border-b border-zinc-800 text-zinc-400 text-[11px] uppercase">
            <tr>
              <th className="py-2.5 px-3">Contact</th>
              <th className="py-2.5 px-3">Stage</th>
              <th className="py-2.5 px-3">Telegram ID</th>
              <th className="py-2.5 px-3">Tags</th>
              <th className="py-2.5 px-3">Source Link</th>
              <th className="py-2.5 px-3">Added</th>
              <th className="py-2.5 px-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-800/60 text-zinc-300">
            {loading ? (
              <TableSkeleton rows={6} columns={7} />
            ) : filteredContacts.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-12 text-center text-zinc-400">
                  No contacts found.
                </td>
              </tr>
            ) : (
              filteredContacts.map((c) => (
                <tr
                  key={c.id}
                  onClick={() => handleSelectContact(c)}
                  className="hover:bg-zinc-900/60 transition-colors cursor-pointer"
                >
                  <td className="py-2.5 px-3 font-sans">
                    <div className="font-medium text-zinc-100">
                      {c.first_name} {c.last_name || ""}
                    </div>
                    {c.username ? (
                      <div className="text-[11px] font-mono text-zinc-400">@{c.username}</div>
                    ) : (
                      <div className="text-[11px] font-mono text-zinc-400">No handle</div>
                    )}
                  </td>
                  <td className="py-2.5 px-3">
                    <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded bg-zinc-800 border border-zinc-700 text-zinc-200">
                      {c.lifecycle_stage}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400">{c.telegram_user_id}</td>
                  <td className="py-2.5 px-3">
                    {c.tags && c.tags.length > 0 ? (
                      <div className="flex items-center gap-1 flex-wrap">
                        {c.tags.slice(0, 2).map((t) => (
                          <span
                            key={t}
                            className="text-[10px] bg-zinc-950 px-1.5 py-0.5 rounded border border-zinc-800 text-zinc-400"
                          >
                            {t}
                          </span>
                        ))}
                        {c.tags.length > 2 && (
                          <span className="text-[10px] text-zinc-500">+{c.tags.length - 2}</span>
                        )}
                      </div>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400 truncate max-w-xs">
                    {c.first_source_link ? (
                      <span className="text-[11px] underline underline-offset-2">
                        {c.first_source_link.replace("https://t.me/+", "+")}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-400 text-[11px] font-mono">
                    {formatISTDate(c.created_at)}
                  </td>
                  <td className="py-2.5 px-3 text-right">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        handleSelectContact(c);
                      }}
                      className="px-2 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-[11px] transition-colors"
                    >
                      Manage
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        {/* Dynamic Pagination Bar (Rows per page in bottom left corner) */}
        <TablePagination
          page={page}
          pageSize={pageSize}
          total={total}
          totalPages={totalPages}
          onPageChange={(newPage) => setPage(newPage)}
          onPageSizeChange={(newSize) => {
            setPageSize(newSize);
            setPage(1);
          }}
          loading={loading}
        />
      </div>

      {/* Slide-over Drawer for Contact Profile & Direct DM */}
      {activeContact && (
        <div className="fixed inset-0 z-50 overflow-hidden bg-zinc-950/70 backdrop-blur-sm flex justify-end">
          <div className="w-full max-w-lg bg-zinc-950 border-l border-zinc-800 h-full flex flex-col justify-between shadow-2xl p-6 overflow-y-auto space-y-6">
            {/* Drawer Header */}
            <div>
              <div className="flex items-start justify-between pb-4 border-b border-zinc-800">
                <div>
                  <h3 className="font-semibold text-zinc-100 text-base">
                    {activeContact.first_name} {activeContact.last_name || ""}
                  </h3>
                  <div className="text-xs font-mono text-zinc-400">
                    {activeContact.username ? `@${activeContact.username}` : "No @username"} • ID:{" "}
                    {activeContact.telegram_user_id}
                  </div>
                </div>
                <button
                  onClick={() => setActiveContact(null)}
                  className="p-1 rounded text-zinc-400 hover:text-zinc-200"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* CRM Profile Form */}
              <div className="space-y-4 pt-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-mono text-zinc-400">Lifecycle Stage</label>
                  <select
                    value={editStage}
                    onChange={(e) => setEditStage(e.target.value)}
                    className="w-full bg-zinc-900 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
                  >
                    <option value="lead">Lead</option>
                    <option value="join_requested">Join Requested</option>
                    <option value="member">Member</option>
                    <option value="vip">VIP</option>
                    <option value="churned">Churned</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-mono text-zinc-400">Tags (comma-separated)</label>
                  <input
                    type="text"
                    value={editTags}
                    onChange={(e) => setEditTags(e.target.value)}
                    placeholder="crypto, vip, high-intent"
                    className="w-full bg-zinc-900 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-mono text-zinc-400">Sales Notes</label>
                  <textarea
                    rows={3}
                    value={editNotes}
                    onChange={(e) => setEditNotes(e.target.value)}
                    placeholder="Add user preferences, communication notes..."
                    className="w-full bg-zinc-900 border border-zinc-800 rounded p-2 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600 resize-none"
                  />
                </div>

                <button
                  onClick={handleSaveContactDetails}
                  disabled={savingDetails}
                  className="w-full py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs font-mono rounded transition-colors disabled:opacity-50"
                >
                  {savingDetails ? "Saving Profile..." : "Update Contact Profile"}
                </button>
              </div>

              {/* Message Audit Trail */}
              <div className="space-y-3 pt-6 border-t border-zinc-800 mt-6">
                <div className="text-xs font-semibold uppercase tracking-wider text-zinc-300 font-mono">
                  Direct MTProto Message History
                </div>

                <div className="bg-zinc-900/40 border border-zinc-800 rounded p-3 min-h-[140px] max-h-48 overflow-y-auto space-y-2">
                  {loadingMessages ? (
                    <div className="text-xs text-zinc-500 font-mono text-center py-4">
                      Loading history...
                    </div>
                  ) : messages.length === 0 ? (
                    <div className="text-xs text-zinc-500 font-mono text-center py-4">
                      No outreach messages sent yet.
                    </div>
                  ) : (
                    messages.map((m) => (
                      <div
                        key={m.id}
                        className="p-2 rounded bg-zinc-900 border border-zinc-800/80 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between text-[10px] font-mono text-zinc-400">
                          <span className="text-zinc-200">{m.status}</span>
                          <span>{formatIST(m.sent_at)}</span>
                        </div>
                        <div className="text-zinc-300 font-sans">{m.message_text}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            {/* Direct 1-on-1 Message Box */}
            <div className="pt-4 border-t border-zinc-800 space-y-2">
              <label className="text-xs font-mono text-zinc-400">
                Send Direct Telegram DM (via MTProto)
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Type direct outreach message..."
                  value={outreachText}
                  onChange={(e) => setOutreachText(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleSendMessage();
                  }}
                  className="flex-1 bg-zinc-900 border border-zinc-800 rounded px-3 py-2 text-xs font-sans text-zinc-200 focus:outline-none focus:border-zinc-600"
                />
                <button
                  onClick={handleSendMessage}
                  disabled={sendingMessage || !outreachText.trim()}
                  className="px-4 py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50 flex items-center gap-1.5"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Send</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

