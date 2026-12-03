export type PlaybackAckStatus = "STARTED" | "COMPLETED" | "FAILED" | "DELIVERY_UNKNOWN";

export interface AnnouncementJob {
  announcementEventId: string;
  text: string;
  languageCode: string;
  expiresAt?: number;
}

export interface TtsProvider {
  isAvailable(): boolean;
  speak(text: string, languageCode: string): Promise<PlaybackAckStatus>;
}

export class WebSpeechTtsProvider implements TtsProvider {
  isAvailable(): boolean {
    return typeof window !== "undefined" && "speechSynthesis" in window;
  }

  speak(text: string, languageCode: string): Promise<PlaybackAckStatus> {
    if (!this.isAvailable()) {
      return Promise.resolve("FAILED");
    }
    return new Promise((resolve) => {
      try {
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = languageCode;
        utterance.rate = 0.95;
        let settled = false;
        const finish = (status: PlaybackAckStatus) => {
          if (!settled) {
            settled = true;
            resolve(status);
          }
        };
        utterance.onend = () => finish("COMPLETED");
        utterance.onerror = () => finish("FAILED");
        setTimeout(() => finish("DELIVERY_UNKNOWN"), 15000);
        window.speechSynthesis.speak(utterance);
      } catch {
        resolve("FAILED");
      }
    });
  }
}

export class ZoneAudioQueue {
  private readonly queue: AnnouncementJob[] = [];
  private readonly seenEventIds = new Set<string>();
  private playing = false;
  private isPrimaryAudio: boolean;
  private audioEnabled: boolean;

  constructor(
    private readonly provider: TtsProvider,
    private readonly onAck: (
      announcementEventId: string,
      status: PlaybackAckStatus,
    ) => Promise<void> | void,
    options: { isPrimaryAudio: boolean; audioEnabled: boolean },
  ) {
    this.isPrimaryAudio = options.isPrimaryAudio;
    this.audioEnabled = options.audioEnabled;
  }

  setAudioEnabled(enabled: boolean): void {
    this.audioEnabled = enabled;
    void this.drain();
  }

  setPrimaryAudio(isPrimary: boolean): void {
    this.isPrimaryAudio = isPrimary;
  }

  enqueue(job: AnnouncementJob): boolean {
    if (this.seenEventIds.has(job.announcementEventId)) {
      return false;
    }
    this.seenEventIds.add(job.announcementEventId);
    if (!this.isPrimaryAudio) {
      return false;
    }
    this.queue.push(job);
    void this.drain();
    return true;
  }

  async drain(): Promise<void> {
    if (this.playing || !this.audioEnabled || !this.isPrimaryAudio) {
      return;
    }
    this.playing = true;
    try {
      while (this.queue.length > 0 && this.audioEnabled && this.isPrimaryAudio) {
        const job = this.queue.shift();
        if (!job) break;
        if (job.expiresAt && Date.now() > job.expiresAt) {
          continue;
        }
        await this.onAck(job.announcementEventId, "STARTED");
        const result = await this.provider.speak(job.text, job.languageCode);
        await this.onAck(job.announcementEventId, result);
      }
    } finally {
      this.playing = false;
    }
  }
}
