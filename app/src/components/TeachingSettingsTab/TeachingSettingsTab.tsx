import { useMutation, useQuery } from '@tanstack/react-query';
import { Loader2, Save, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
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
import type { LanguageCode } from '@/lib/constants/languages';
import type { TeachingSettingsResponse, LlmModel } from '@/lib/api/types';

export function TeachingSettingsTab() {
  const query = useQuery<TeachingSettingsResponse>({
    queryKey: ['teaching-settings'],
    queryFn: () => apiClient.getTeachingSettings(),
  });

  const [nativeLanguage, setNativeLanguage] = useState<LanguageCode>('en');
  const [targetLanguage, setTargetLanguage] = useState<LanguageCode>('yue');
  const [teachingStyle, setTeachingStyle] = useState('');
  const [llmBaseUrl, setLlmBaseUrl] = useState('');
  const [llmApiKeysText, setLlmApiKeysText] = useState('');
  const [llmModel, setLlmModel] = useState('');
  const [availableModels, setAvailableModels] = useState<LlmModel[]>([]);
  const [modelsFetchError, setModelsFetchError] = useState('');
  const [isFetchingModels, setIsFetchingModels] = useState(false);

  useEffect(() => {
    if (!query.data) return;
    setNativeLanguage(query.data.native_language);
    setTargetLanguage(query.data.target_language);
    setTeachingStyle(query.data.teaching_style || '');
    setLlmBaseUrl(query.data.llm_base_url || '');
    setLlmApiKeysText('');
    setLlmModel(query.data.llm_model || '');
  }, [query.data]);

  const fetchModels = async () => {
    setIsFetchingModels(true);
    setModelsFetchError('');
    try {
      const res = await apiClient.getLlmModels();
      setAvailableModels(res.models || []);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      setModelsFetchError(msg);
      setAvailableModels([]);
    } finally {
      setIsFetchingModels(false);
    }
  };

  const mutation = useMutation<TeachingSettingsResponse, Error, void>({
    mutationFn: () => {
      const keysLines = llmApiKeysText
        .split('\n')
        .map((k: string) => k.trim())
        .filter((k: string) => k.length > 0);

      return apiClient.updateTeachingSettings({
        native_language: nativeLanguage,
        target_language: targetLanguage,
        teaching_style: teachingStyle || null,
        llm_base_url: llmBaseUrl || null,
        ...(keysLines.length > 0 ? { llm_api_keys: keysLines } : {}),
        llm_model: llmModel || null,
      });
    },
    onSuccess: () => {
      query.refetch();
      setLlmApiKeysText('');
    },
  });

  if (query.isLoading) {
    return (
      <div className="h-full flex items-center justify-center text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin mr-2" />
        Loading settings...
      </div>
    );
  }

  const maskedKeys = query.data?.llm_api_keys ?? [];

  return (
    <div className="max-w-3xl space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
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
        <Label>Teaching Style</Label>
        <Textarea
          value={teachingStyle}
          onChange={(e: { target: { value: string } }) => setTeachingStyle(e.target.value)}
          placeholder="Optional style prompt"
          className="min-h-[120px]"
        />
      </div>

      <div>
        <Label>LLM Base URL</Label>
        <Input value={llmBaseUrl} onChange={(e: { target: { value: string } }) => setLlmBaseUrl(e.target.value)} placeholder="https://..." />
      </div>

      <div>
        <Label>LLM API Keys (one per line, leave empty to keep existing)</Label>
        <Textarea
          value={llmApiKeysText}
          onChange={(e: { target: { value: string } }) => setLlmApiKeysText(e.target.value)}
          placeholder={maskedKeys.length > 0 ? maskedKeys.join('\n') : 'sk-xxx\nsk-yyy'}
          className="min-h-[80px] font-mono text-sm"
        />
        {maskedKeys.length > 0 && (
          <p className="text-xs text-muted-foreground mt-1">
            {maskedKeys.length} key(s) configured: {maskedKeys.join(', ')}
          </p>
        )}
      </div>

      <div>
        <div className="flex items-center gap-2 mb-1">
          <Label>LLM Model</Label>
          <Button
            variant="ghost"
            size="sm"
            onClick={fetchModels}
            disabled={isFetchingModels}
            className="h-6 px-2 text-xs"
          >
            {isFetchingModels ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
            <span className="ml-1">Fetch Models</span>
          </Button>
        </div>
        {availableModels.length > 0 ? (
          <Select value={llmModel} onValueChange={(v: string) => setLlmModel(v)}>
            <SelectTrigger><SelectValue placeholder="Select a model" /></SelectTrigger>
            <SelectContent>
              {availableModels.map((m) => (
                <SelectItem key={m.id} value={m.id}>{m.id}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : (
          <Input value={llmModel} onChange={(e: { target: { value: string } }) => setLlmModel(e.target.value)} placeholder="gemini-2.5-flash" />
        )}
        {modelsFetchError && (
          <p className="text-xs text-destructive mt-1">{modelsFetchError}</p>
        )}
      </div>

      <Button onClick={() => mutation.mutate()} disabled={mutation.isPending}>
        {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4 mr-2" />}
        Save Settings
      </Button>

      {mutation.error && <div className="text-sm text-destructive">{(mutation.error as Error).message}</div>}
      {mutation.isSuccess && <div className="text-sm text-green-600">Settings saved.</div>}
    </div>
  );
}
