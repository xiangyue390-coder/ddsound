import { useMutation } from '@tanstack/react-query';
import { Loader2, Languages } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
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
import type { TranslationSpeakRequest, TranslationSpeakResponse } from '@/lib/api/types';
import type { LanguageCode } from '@/lib/constants/languages';

export function TranslateSpeakTab() {
  const { data: profiles } = useProfiles();

  const [profileId, setProfileId] = useState('');
  const [sourceLanguage, setSourceLanguage] = useState<LanguageCode | 'auto'>('auto');
  const [targetLanguage, setTargetLanguage] = useState<LanguageCode>('yue');
  const [modelSize, setModelSize] = useState<'1.7B' | '0.6B'>('1.7B');
  const [text, setText] = useState('');
  const [result, setResult] = useState<TranslationSpeakResponse | null>(null);

  useEffect(() => {
    if (!profileId && profiles && profiles.length > 0) {
      setProfileId(profiles[0].id);
    }
  }, [profileId, profiles]);

  const mutation = useMutation<TranslationSpeakResponse, Error, void>({
    mutationFn: async () => {
      const payload: TranslationSpeakRequest = {
        text,
        target_language: targetLanguage,
        profile_id: profileId,
        model_size: modelSize,
        ...(sourceLanguage !== 'auto' ? { source_language: sourceLanguage as LanguageCode } : {}),
      };
      return apiClient.translateAndSpeak(payload);
    },
    onSuccess: (data: TranslationSpeakResponse) => {
      setResult(data);
    },
  });

  const onSubmit = async () => {
    if (!profileId || !text.trim() || mutation.isPending) return;
    await mutation.mutateAsync();
  };

  return (
    <div className="h-full grid grid-cols-1 lg:grid-cols-2 gap-6 min-h-0">
      <div className="space-y-4">
        <div>
          <Label>Voice Profile</Label>
          <Select value={profileId} onValueChange={setProfileId}>
            <SelectTrigger>
              <SelectValue placeholder="Select profile" />
            </SelectTrigger>
            <SelectContent>
              {(profiles ?? []).map((p) => (
                <SelectItem key={p.id} value={p.id}>{p.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <Label>Source Language</Label>
            <Select value={sourceLanguage} onValueChange={(v: string) => setSourceLanguage(v as LanguageCode | 'auto')}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="auto">Auto Detect</SelectItem>
                {LANGUAGE_OPTIONS.map((l) => (
                  <SelectItem key={l.value} value={l.value}>{l.label}</SelectItem>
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
        </div>

        <div>
          <Label>Model Size</Label>
          <Select value={modelSize} onValueChange={(v: string) => setModelSize(v as '1.7B' | '0.6B')}>
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="1.7B">1.7B</SelectItem>
              <SelectItem value="0.6B">0.6B</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div>
          <Label>Input Text</Label>
          <Textarea
            value={text}
            onChange={(e: { target: { value: string } }) => setText(e.target.value)}
            placeholder="Type text to translate and speak"
            className="min-h-[200px]"
          />
        </div>

        <Button onClick={onSubmit} disabled={mutation.isPending || !profileId || !text.trim()}>
          {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Translate & Speak'}
        </Button>

        {mutation.error && <div className="text-sm text-destructive">{(mutation.error as Error).message}</div>}
      </div>

      <div className="border rounded-lg p-4 min-h-0 overflow-y-auto">
        {!result ? (
          <div className="h-full flex items-center justify-center text-muted-foreground text-sm">
            <Languages className="h-4 w-4 mr-2" />
            Translation result will appear here.
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <div className="text-xs uppercase text-muted-foreground mb-1">Original</div>
              <div className="rounded-md bg-muted/50 p-3 text-sm">{result.original_text}</div>
            </div>

            <div>
              <div className="text-xs uppercase text-muted-foreground mb-1">Translated</div>
              <div className="rounded-md bg-primary/10 p-3 text-sm">{result.translated_text}</div>
            </div>

            <div>
              <div className="text-xs uppercase text-muted-foreground mb-1">Audio</div>
              <audio controls className="w-full" src={apiClient.getAudioUrl(result.generation_id)} />
            </div>

            <div className="text-xs text-muted-foreground">Duration: {result.duration.toFixed(2)}s</div>
          </div>
        )}
      </div>
    </div>
  );
}
