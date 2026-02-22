import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Loader2, MessageSquare } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import type { ChangeEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { apiClient } from '@/lib/api/client';
import { LANGUAGE_OPTIONS } from '@/lib/constants/languages';
import { useProfiles } from '@/lib/hooks/useProfiles';
import type {
  ChatConversationDetailResponse,
  ChatConversationListResponse,
  ChatConversationResponse,
  ChatRequest,
} from '@/lib/api/types';
import type { LanguageCode } from '@/lib/constants/languages';

interface ViewMessage {
  role: 'user' | 'assistant';
  content: string;
  audioUrl?: string;
}

interface SendResult {
  conversationId?: string;
  assistantText: string;
  audioUrl?: string;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (typeof value === 'object' && value !== null) return value as Record<string, unknown>;
  return {};
}

export function ChatTab() {
  const queryClient = useQueryClient();
  const { data: profiles } = useProfiles();

  const [profileId, setProfileId] = useState('');
  const [targetLanguage, setTargetLanguage] = useState<LanguageCode>('yue');
  const [nativeLanguage, setNativeLanguage] = useState<LanguageCode>('en');
  const [teachingStyle, setTeachingStyle] = useState('');
  const [modelSize, setModelSize] = useState<'1.7B' | '0.6B'>('1.7B');
  const [stream, setStream] = useState(true);
  const [input, setInput] = useState('');
  const [selectedConversationId, setSelectedConversationId] = useState<string | undefined>();
  const [liveMessages, setLiveMessages] = useState<ViewMessage[]>([]);

  const profileOptions = profiles ?? [];

  useEffect(() => {
    if (!profileId && profileOptions.length > 0) {
      setProfileId(profileOptions[0].id);
    }
  }, [profileId, profileOptions]);

  const conversationsQuery = useQuery<ChatConversationListResponse>({
    queryKey: ['chat-conversations'],
    queryFn: () => apiClient.listChatConversations(50, 0),
  });

  const conversationDetailQuery = useQuery<ChatConversationDetailResponse>({
    queryKey: ['chat-conversation-detail', selectedConversationId],
    queryFn: () => apiClient.getChatConversationDetail(selectedConversationId || ''),
    enabled: !!selectedConversationId,
  });

  useEffect(() => {
    if (conversationDetailQuery.data) {
      setLiveMessages(
        conversationDetailQuery.data.messages.map((m: ChatConversationDetailResponse['messages'][number]) => ({
          role: m.role,
          content: m.content,
          audioUrl: m.generation_id ? apiClient.getAudioUrl(m.generation_id) : undefined,
        })),
      );
    }
  }, [conversationDetailQuery.data]);

  const sendMutation = useMutation<SendResult, Error, ChatRequest>({
    mutationFn: async (payload: ChatRequest) => {
      if (!payload.stream) {
        const result = await apiClient.chatSync(payload);
        return {
          conversationId: result.conversation_id,
          assistantText: result.reply_text,
          audioUrl: apiClient.getAudioUrl(result.generation_id),
        };
      }

      let conversationId = payload.conversation_id;
      let assistantText = '';
      let audioUrl: string | undefined;

      setLiveMessages((prev: ViewMessage[]) => [...prev, { role: 'assistant', content: '...' }]);

      for await (const evt of apiClient.chatStream(payload)) {
        const data = asRecord(evt.data);

        if (evt.event === 'conversation') {
          const id = data.conversation_id;
          if (typeof id === 'string' && id) {
            conversationId = id;
            setSelectedConversationId(id);
          }
        }

        if (evt.event === 'text_delta') {
          const delta = data.delta;
          if (typeof delta === 'string') {
            assistantText += delta;
            setLiveMessages((prev: ViewMessage[]) => {
              const next = [...prev];
              next[next.length - 1] = { role: 'assistant', content: assistantText || '...' };
              return next;
            });
          }
        }

        if (evt.event === 'text_done') {
          const fullText = data.full_text;
          if (typeof fullText === 'string') {
            assistantText = fullText;
            setLiveMessages((prev) => {
              const next = [...prev];
              next[next.length - 1] = { role: 'assistant', content: assistantText || '...' };
              return next;
            });
          }
        }

        if (evt.event === 'audio_done') {
          const generationId = data.generation_id;
          if (typeof generationId === 'string') {
            audioUrl = apiClient.getAudioUrl(generationId);
            setLiveMessages((prev: ViewMessage[]) => {
              const next = [...prev];
              next[next.length - 1] = { role: 'assistant', content: assistantText || '...', audioUrl };
              return next;
            });
          }
        }

        if (evt.event === 'error') {
          const detail = data.detail;
          throw new Error(typeof detail === 'string' ? detail : 'Chat stream failed');
        }
      }

      return { conversationId, assistantText, audioUrl };
    },
    onSuccess: (result: SendResult) => {
      if (result.conversationId) setSelectedConversationId(result.conversationId);
      queryClient.invalidateQueries({ queryKey: ['chat-conversations'] });
      if (result.conversationId) {
        queryClient.invalidateQueries({ queryKey: ['chat-conversation-detail', result.conversationId] });
      }
    },
  });

  const onSend = async () => {
    const message = input.trim();
    if (!message || !profileId || sendMutation.isPending) return;

    setLiveMessages((prev: ViewMessage[]) => [...prev, { role: 'user', content: message }]);
    setInput('');

    await sendMutation.mutateAsync({
      message,
      profile_id: profileId,
      target_language: targetLanguage,
      native_language: nativeLanguage,
      teaching_style: teachingStyle || undefined,
      conversation_id: selectedConversationId,
      model_size: modelSize,
      stream,
    });
  };

  const conversationItems = useMemo(
    () => (conversationsQuery.data?.items ?? []) as ChatConversationResponse[],
    [conversationsQuery.data],
  );

  return (
    <div className="h-full grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6 min-h-0">
      <div className="border rounded-lg p-3 overflow-y-auto">
        <div className="text-sm font-semibold mb-3">Conversations</div>
        <div className="space-y-2">
          {conversationItems.map((c: ChatConversationResponse) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSelectedConversationId(c.id)}
              className={`w-full text-left rounded-md px-3 py-2 text-sm transition ${
                selectedConversationId === c.id ? 'bg-primary/10 border border-primary/30' : 'bg-muted/40'
              }`}
            >
              <div className="font-medium truncate">{c.target_language} · {c.native_language}</div>
              <div className="text-xs text-muted-foreground truncate">{c.id}</div>
            </button>
          ))}
          {conversationItems.length === 0 && (
            <div className="text-xs text-muted-foreground">No conversations yet.</div>
          )}
        </div>
      </div>

      <div className="flex flex-col min-h-0 gap-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <Label>Voice Profile</Label>
            <Select value={profileId} onValueChange={setProfileId}>
              <SelectTrigger>
                <SelectValue placeholder="Select profile" />
              </SelectTrigger>
              <SelectContent>
                {profileOptions.map((p) => (
                  <SelectItem key={p.id} value={p.id}>{p.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label>Target Language</Label>
            <Select value={targetLanguage} onValueChange={(v: string) => setTargetLanguage(v as LanguageCode)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {LANGUAGE_OPTIONS.map((l) => (
                  <SelectItem key={l.value} value={l.value}>{l.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div>
            <Label>Native Language</Label>
            <Select value={nativeLanguage} onValueChange={(v: string) => setNativeLanguage(v as LanguageCode)}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {LANGUAGE_OPTIONS.map((l) => (
                  <SelectItem key={l.value} value={l.value}>{l.label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <Label>Teaching Style</Label>
            <Input value={teachingStyle} onChange={(e: ChangeEvent<HTMLInputElement>) => setTeachingStyle(e.target.value)} placeholder="Optional guidance" />
          </div>
          <div className="flex items-end gap-3">
            <div className="flex-1">
              <Label>Model Size</Label>
              <Select value={modelSize} onValueChange={(v) => setModelSize(v as '1.7B' | '0.6B')}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="1.7B">1.7B</SelectItem>
                  <SelectItem value="0.6B">0.6B</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <label className="text-sm flex items-center gap-2 pb-2">
              <input type="checkbox" checked={stream} onChange={(e: ChangeEvent<HTMLInputElement>) => setStream(e.target.checked)} />
              Stream
            </label>
          </div>
        </div>

        <div className="border rounded-lg p-4 flex-1 min-h-0 overflow-y-auto space-y-3">
          {liveMessages.length === 0 && (
            <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
              <MessageSquare className="h-4 w-4 mr-2" />
              Start a conversation.
            </div>
          )}
          {liveMessages.map((m: ViewMessage, idx: number) => (
            <div key={`${m.role}-${idx}`} className="space-y-1">
              <div className={`text-xs uppercase tracking-wide ${m.role === 'assistant' ? 'text-primary' : 'text-muted-foreground'}`}>
                {m.role}
              </div>
              <div className={`rounded-lg px-3 py-2 text-sm ${m.role === 'assistant' ? 'bg-primary/10' : 'bg-muted/60'}`}>
                {m.content}
              </div>
              {m.audioUrl && <audio controls className="w-full" src={m.audioUrl} />}
            </div>
          ))}
        </div>

        <div className="flex gap-3">
          <Textarea
            value={input}
            onChange={(e: ChangeEvent<HTMLTextAreaElement>) => setInput(e.target.value)}
            placeholder="Type your message"
            className="min-h-[64px]"
          />
          <Button onClick={onSend} disabled={sendMutation.isPending || !profileId || !input.trim()}>
            {sendMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Send'}
          </Button>
        </div>

        {sendMutation.error && (
          <div className="text-sm text-destructive">{(sendMutation.error as Error).message}</div>
        )}
      </div>
    </div>
  );
}
