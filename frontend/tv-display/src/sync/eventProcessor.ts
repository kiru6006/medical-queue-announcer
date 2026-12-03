export interface DisplayEventEnvelope {
  event_id: string;
  event_type: string;
  sequence_number: number;
  timestamp: string;
  payload: Record<string, unknown>;
}

export type ProcessResult = "APPLIED" | "DUPLICATE_IGNORED" | "GAP_RESYNC_REQUIRED";

export class DisplayEventProcessor {
  private readonly seenIds = new Set<string>();
  private lastSequence: number;

  constructor(initialSequence: number) {
    this.lastSequence = initialSequence;
  }

  resetCursor(snapshotSequence: number): void {
    this.lastSequence = snapshotSequence;
  }

  get currentSequence(): number {
    return this.lastSequence;
  }

  process(
    evt: DisplayEventEnvelope,
    onApply: (evt: DisplayEventEnvelope) => void,
    onResyncRequired: () => void,
  ): ProcessResult {
    if (this.seenIds.has(evt.event_id)) {
      return "DUPLICATE_IGNORED";
    }
    if (evt.sequence_number > this.lastSequence + 1) {
      onResyncRequired();
      return "GAP_RESYNC_REQUIRED";
    }
    this.seenIds.add(evt.event_id);
    if (evt.sequence_number > this.lastSequence) {
      this.lastSequence = evt.sequence_number;
    }
    onApply(evt);
    return "APPLIED";
  }
}
