import React, { useState, useEffect, useCallback } from "react";
import {
  Radio,
  RefreshCw,
  Plus,
  Link as LinkIcon,
  Link2,
  ShieldCheck,
  Check,
  Copy,
  Users,
  Send,
  ExternalLink,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { fetchApi, postApi } from "../lib/api";
import type { ChannelItem } from "../types/api";
import { ChannelRawReportView } from "../components/channels/ChannelRawReportView";

interface InviteLinkItem {
  link: string;
  title: string | null;
  usage: number;
  requested: number;
  request_needed: boolean;
  revoked: boolean;
  permanent: boolean;
  created_at: string | null;
  expire_date: string | null;
}

interface ChannelInviteLinks {
  channel_id: number;
  channel_title: string;
  telegram_channel_id: number;
  total_joined_through_links: number;
  total_pending_requests: number;
  active_links: InviteLinkItem[];
  revoked_links: InviteLinkItem[];
}

export const ChannelsView: React.FC = () => {
  const { channels, refreshChannels, setSelectedChannelId, showToast } = useApp();
  const [syncing, setSyncing] = useState(false);
  const [creatingLinkForChannel, setCreatingLinkForChannel] = useState<number | null>(null);
  const [viewingLinksChannel, setViewingLinksChannel] = useState<ChannelInviteLinks | null>(null);
  const [linkTitle, setLinkTitle] = useState("");
  const [generatedLink, setGeneratedLink] = useState<string | null>(null);
  const [processingLink, setProcessingLink] = useState(false);

  // Map of channelId -> ChannelInviteLinks
  const [channelLinksMap, setChannelLinksMap] = useState<Record<number, ChannelInviteLinks>>({});
  const [loadingLinks, setLoadingLinks] = useState(false);
  const [inspectingChannel, setInspectingChannel] = useState<ChannelItem | null>(null);

  const loadAllInviteLinks = useCallback(async () => {
    setLoadingLinks(true);
    try {
      const res = await fetchApi<any>("/channels/invite-links/overview");
      const list: ChannelInviteLinks[] = res?.channels || [];
      const map: Record<number, ChannelInviteLinks> = {};
      for (const item of list) {
        map[item.channel_id] = item;
      }
      setChannelLinksMap(map);
    } catch (err: any) {
      console.warn("Could not load invite links overview:", err);
    } finally {
      setLoadingLinks(false);
    }
  }, []);

  useEffect(() => {
    loadAllInviteLinks();
  }, [loadAllInviteLinks, channels]);

  const handleSyncFromTelegram = async () => {
    setSyncing(true);
    try {
      const res = await postApi<any>("/channels/sync");
      showToast(
        `Channels Synced: ${res.synced_count} updated, ${res.deactivated_count} inactive`,
        "success"
      );
      await refreshChannels();
      await loadAllInviteLinks();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to sync channels", "error");
    } finally {
      setSyncing(false);
    }
  };

  const handleCreateInviteLink = async (channelId: number) => {
    if (!linkTitle.trim()) {
      showToast("Please enter a link title (e.g. Meta Ad Campaign 01)", "error");
      return;
    }

    setProcessingLink(true);
    try {
      const res = await postApi<any>(`/channels/${channelId}/invite-links`, {
        title: linkTitle.trim(),
        request_needed: true,
      });
      const createdUrl = res.link || res.data?.link;
      setGeneratedLink(createdUrl);
      showToast("Join-request invite link generated successfully", "success");
      await loadAllInviteLinks();
    } catch (err: any) {
      showToast(err?.response?.data?.message || "Failed to generate link", "error");
    } finally {
      setProcessingLink(false);
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    showToast("Invite link copied to clipboard", "success");
  };

  if (inspectingChannel) {
    return (
      <ChannelRawReportView
        channel={inspectingChannel}
        onBack={() => setInspectingChannel(null)}
      />
    );
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-zinc-800 gap-4">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100 tracking-tight">Channels Hub</h1>
          <p className="text-xs text-zinc-400 font-mono mt-0.5">
            Discover Telegram dialogs, inspect active invite links, and audit MTProto administrative privileges
          </p>
        </div>

        <button
          onClick={handleSyncFromTelegram}
          disabled={syncing}
          className="flex items-center gap-2 px-3 py-1.5 text-xs font-semibold bg-zinc-100 hover:bg-zinc-200 text-zinc-950 rounded transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
          <span>{syncing ? "Scanning MTProto..." : "Sync Channels from Telegram"}</span>
        </button>
      </div>

      {/* Channel Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {channels.map((ch) => {
          const linksData = channelLinksMap[ch.id];
          const activeLinks = linksData?.active_links || [];
          const totalJoinedLinks = linksData?.total_joined_through_links || 0;

          return (
            <div
              key={ch.id}
              className="bg-zinc-900/40 border border-zinc-800 rounded p-4 flex flex-col justify-between space-y-4 hover:border-zinc-700 transition-colors"
            >
              <div className="space-y-3">
                {/* Title & Role */}
                <div className="flex items-start justify-between gap-2">
                  <div
                    onClick={() => setInspectingChannel(ch)}
                    className="cursor-pointer group"
                    title="Click to open full raw channel report"
                  >
                    <h3 className="font-semibold text-zinc-100 text-sm group-hover:underline">
                      {ch.title}
                    </h3>
                    <div className="text-[11px] font-mono text-zinc-400">
                      {ch.username ? `@${ch.username}` : "Private channel"} • ID: {ch.id} • Click for raw report →
                    </div>
                  </div>
                  <span className="text-[10px] uppercase font-mono px-2 py-0.5 bg-zinc-800 text-zinc-300 rounded border border-zinc-700">
                    {ch.role}
                  </span>
                </div>

                {/* Invite Links Inside Card */}
                <div className="space-y-2 border-t border-zinc-800/80 pt-3">
                  <div className="flex items-center justify-between text-[10px] uppercase font-mono text-zinc-400">
                    <span className="flex items-center gap-1.5">
                      <Link2 className="w-3 h-3 text-zinc-400" />
                      <span>Invite Links & Attribution</span>
                    </span>
                    {totalJoinedLinks > 0 && (
                      <span className="text-zinc-200 font-semibold lowercase">
                        {totalJoinedLinks} joined
                      </span>
                    )}
                  </div>

                  {loadingLinks && !linksData ? (
                    <div className="text-[11px] font-mono text-zinc-500 py-1">
                      Loading invite links...
                    </div>
                  ) : activeLinks.length > 0 ? (
                    <div className="space-y-1.5">
                      {activeLinks.slice(0, 2).map((l, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between bg-zinc-950/80 border border-zinc-800/80 px-2.5 py-1.5 rounded text-[11px] font-mono"
                        >
                          <div className="flex items-center gap-1.5 min-w-0 pr-2">
                            <span className="text-zinc-200 font-medium truncate max-w-[120px]">
                              {l.title || (l.permanent ? "Primary Link" : "Invite Link")}
                            </span>
                            <span className="text-zinc-500 text-[10px] truncate max-w-[90px]">
                              {l.link.replace("https://t.me/+", "+")}
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            {l.usage > 0 && (
                              <span className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 text-[10px] font-semibold">
                                {l.usage} joined
                              </span>
                            )}
                            {l.requested > 0 && (
                              <span className="px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 text-[10px] border border-zinc-700">
                                {l.requested} req
                              </span>
                            )}
                            <button
                              onClick={() => copyToClipboard(l.link)}
                              className="p-1 text-zinc-400 hover:text-zinc-100 rounded hover:bg-zinc-800 transition-colors"
                              title="Copy invite link"
                            >
                              <Copy className="w-3 h-3" />
                            </button>
                          </div>
                        </div>
                      ))}

                      {activeLinks.length > 2 && (
                        <button
                          onClick={() => setViewingLinksChannel(linksData)}
                          className="text-[10px] font-mono text-zinc-400 hover:text-zinc-200 underline underline-offset-2 pt-0.5 flex items-center gap-1"
                        >
                          <span>View all {activeLinks.length} active links</span>
                          <span>→</span>
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="text-[11px] font-mono text-zinc-500 py-1 flex items-center justify-between">
                      <span>No custom links created</span>
                      {ch.can_invite_users && (
                        <button
                          onClick={() => {
                            setCreatingLinkForChannel(ch.id);
                            setGeneratedLink(null);
                            setLinkTitle("");
                          }}
                          className="text-[10px] text-zinc-300 hover:text-zinc-100 underline underline-offset-2"
                        >
                          + Create
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {/* Permissions Checklist */}
                <div className="space-y-1.5 border-t border-zinc-800/80 pt-3">
                  <div className="text-[10px] uppercase font-mono text-zinc-400">Permissions Audit</div>
                  <div className="grid grid-cols-2 gap-1 text-[11px] font-mono text-zinc-300">
                    <div className="flex items-center gap-1.5">
                      <Check
                        className={`w-3 h-3 ${
                          ch.can_invite_users ? "text-zinc-200" : "text-zinc-600"
                        }`}
                      />
                      <span className={ch.can_invite_users ? "text-zinc-200" : "text-zinc-600"}>
                        Invite users
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Check
                        className={`w-3 h-3 ${
                          ch.can_post_messages ? "text-zinc-200" : "text-zinc-600"
                        }`}
                      />
                      <span className={ch.can_post_messages ? "text-zinc-200" : "text-zinc-600"}>
                        Post messages
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Check
                        className={`w-3 h-3 ${
                          ch.can_restrict_members ? "text-zinc-200" : "text-zinc-600"
                        }`}
                      />
                      <span className={ch.can_restrict_members ? "text-zinc-200" : "text-zinc-600"}>
                        Restrict/Ban
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Check
                        className={`w-3 h-3 ${
                          ch.can_edit_messages ? "text-zinc-200" : "text-zinc-600"
                        }`}
                      />
                      <span className={ch.can_edit_messages ? "text-zinc-200" : "text-zinc-600"}>
                        Edit posts
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Bottom Actions */}
              <div className="pt-3 border-t border-zinc-800 flex items-center justify-between gap-2">
                <button
                  onClick={() => {
                    setSelectedChannelId(ch.id);
                    showToast(`Selected channel: ${ch.title}`, "info");
                  }}
                  className="text-xs font-mono text-zinc-400 hover:text-zinc-100 transition-colors"
                >
                  Set as Active
                </button>
                <div className="flex items-center gap-2">
                  {activeLinks.length > 0 && (
                    <button
                      onClick={() => setViewingLinksChannel(linksData)}
                      className="text-xs font-mono text-zinc-400 hover:text-zinc-200 px-2 py-1 rounded hover:bg-zinc-800 transition-colors"
                    >
                      Links ({activeLinks.length})
                    </button>
                  )}
                  <button
                    onClick={() => {
                      setCreatingLinkForChannel(ch.id);
                      setGeneratedLink(null);
                      setLinkTitle("");
                    }}
                    className="flex items-center gap-1 text-xs font-mono bg-zinc-800 hover:bg-zinc-700 text-zinc-200 px-2.5 py-1 rounded transition-colors"
                  >
                    <Plus className="w-3 h-3" />
                    <span>Create Link</span>
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* View All Links Modal */}
      {viewingLinksChannel && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-2xl w-full p-5 space-y-4 shadow-xl font-mono">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <div>
                <h3 className="text-sm font-semibold text-zinc-100 font-sans">
                  {viewingLinksChannel.channel_title} — Invite Links
                </h3>
                <div className="text-[11px] text-zinc-400">
                  {viewingLinksChannel.total_joined_through_links} total joined • {viewingLinksChannel.total_pending_requests} pending requests
                </div>
              </div>
              <button
                onClick={() => setViewingLinksChannel(null)}
                className="text-zinc-400 hover:text-zinc-200 text-xs"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="max-h-96 overflow-y-auto space-y-2">
              {viewingLinksChannel.active_links.map((l, idx) => (
                <div
                  key={idx}
                  className="bg-zinc-950 border border-zinc-800 p-3 rounded flex items-center justify-between text-xs gap-3"
                >
                  <div className="space-y-0.5 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-zinc-100 font-sans">
                        {l.title || (l.permanent ? "Primary Link" : "Invite Link")}
                      </span>
                      {l.request_needed && (
                        <span className="text-[9px] uppercase px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 border border-zinc-700">
                          Approval Req
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-zinc-400 truncate select-all">
                      {l.link}
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <div className="text-right">
                      <div className="text-zinc-200 font-semibold">{l.usage} joined</div>
                      {l.requested > 0 && (
                        <div className="text-[10px] text-zinc-400">{l.requested} pending req</div>
                      )}
                    </div>
                    <button
                      onClick={() => copyToClipboard(l.link)}
                      className="p-1.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200"
                      title="Copy Link"
                    >
                      <Copy className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setViewingLinksChannel(null)}
                className="px-4 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded transition-colors"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Invite Link Modal */}
      {creatingLinkForChannel !== null && (
        <div className="fixed inset-0 bg-zinc-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-zinc-900 border border-zinc-800 rounded max-w-md w-full p-5 space-y-4 shadow-xl">
            <div className="flex items-center justify-between pb-3 border-b border-zinc-800">
              <h3 className="text-sm font-semibold text-zinc-100">
                Create Tracked Invite Link
              </h3>
              <button
                onClick={() => setCreatingLinkForChannel(null)}
                className="text-zinc-400 hover:text-zinc-200 text-xs font-mono"
              >
                Close
              </button>
            </div>

            <p className="text-xs text-zinc-400 font-mono">
              Creates a Telegram link with <span className="text-zinc-200 font-semibold">Admin Approval Required</span> so prospective users enter the join request queue for attribution.
            </p>

            <div className="space-y-2">
              <label className="text-xs text-zinc-300 font-mono">Link Label / Campaign Name</label>
              <input
                type="text"
                placeholder="e.g. Meta Ad Campaign 01"
                value={linkTitle}
                onChange={(e) => setLinkTitle(e.target.value)}
                className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs font-mono text-zinc-200 focus:outline-none focus:border-zinc-600"
              />
            </div>

            {generatedLink ? (
              <div className="bg-zinc-950 border border-zinc-800 p-3 rounded space-y-2">
                <div className="text-[11px] font-mono text-zinc-400">Generated Trackable Link:</div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-zinc-200 truncate select-all">
                    {generatedLink}
                  </span>
                  <button
                    onClick={() => copyToClipboard(generatedLink)}
                    className="p-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-200 flex-shrink-0"
                    title="Copy Link"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ) : (
              <button
                onClick={() => handleCreateInviteLink(creatingLinkForChannel)}
                disabled={processingLink}
                className="w-full py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 font-semibold text-xs rounded transition-colors disabled:opacity-50"
              >
                {processingLink ? "Generating Link..." : "Generate Invite Link"}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
