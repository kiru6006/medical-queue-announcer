import { describe, expect, it, vi } from "vitest";
import {
  ZoneAudioQueue,
  type PlaybackAckStatus,
  type TtsProvider,
} from "../audio/zoneAudioQueue";
import { DisplayEventProcessor } from "./eventProcessor";

describe("DisplayEventProcessor", () => {
  it("ignores duplicate event IDs and triggers resync on sequence gap", () => {
    const processor = new DisplayEventProcessor(5);
    const applied: string[] = [];
    const onResync = vi.fn();

    const r1 = processor.process(
      {
        event_id: "evt-6",
        event_type: "patient.called",
        sequence_number: 6,
        timestamp: "2026-12-03T10:00:00Z",
        payload: {},
      },
      (e) => applied.push(e.event_id),
      onResync,
    );
    expect(r1).toBe("APPLIED");
    expect(applied).toEqual(["evt-6"]);

    // Duplicate event_id is ignored
    const rDup = processor.process(
      {
        event_id: "evt-6",
        event_type: "patient.called",
        sequence_number: 6,
        timestamp: "2026-12-03T10:00:00Z",
        payload: {},
      },
      (e) => applied.push(e.event_id),
      onResync,
    );
    expect(rDup).toBe("DUPLICATE_IGNORED");
    expect(applied).toEqual(["evt-6"]);
    expect(onResync).not.toHaveBeenCalled();

    // Sequence gap (6 -> 9) triggers snapshot resync
    const rGap = processor.process(
      {
        event_id: "evt-9",
        event_type: "patient.called",
        sequence_number: 9,
        timestamp: "2026-12-03T10:00:02Z",
        payload: {},
      },
      (e) => applied.push(e.event_id),
      onResync,
    );
    expect(rGap).toBe("GAP_RESYNC_REQUIRED");
    expect(onResync).toHaveBeenCalledTimes(1);
  });
});

describe("ZoneAudioQueue", () => {
  it("plays announcements strictly sequentially with zero overlap and respects primary fencing", async () => {
    let activeSpeakers = 0;
    let maxConcurrent = 0;
    const spokenTexts: string[] = [];

    const mockProvider: TtsProvider = {
      isAvailable: () => true,
      async speak(text: string): Promise<PlaybackAckStatus> {
        activeSpeakers += 1;
        maxConcurrent = Math.max(maxConcurrent, activeSpeakers);
        spokenTexts.push(text);
        await new Promise((r) => setTimeout(r, 15));
        activeSpeakers -= 1;
        return "COMPLETED";
      },
    };

    const acks: Array<[string, PlaybackAckStatus]> = [];
    const queue = new ZoneAudioQueue(
      mockProvider,
      (id, status) => {
        acks.push([id, status]);
      },
      { isPrimaryAudio: true, audioEnabled: true },
    );

    queue.enqueue({
      announcementEventId: "ann-1",
      text: "Attention please. Token GM-001, please proceed to Room 01.",
      languageCode: "en-IN",
    });
    // Duplicate announcement ID ignored
    queue.enqueue({
      announcementEventId: "ann-1",
      text: "Duplicate should not play",
      languageCode: "en-IN",
    });
    queue.enqueue({
      announcementEventId: "ann-2",
      text: "Attention please. Token GM-002, please proceed to Room 02.",
      languageCode: "en-IN",
    });

    await new Promise((r) => setTimeout(r, 80));

    expect(maxConcurrent).toBe(1);
    expect(spokenTexts).toEqual([
      "Attention please. Token GM-001, please proceed to Room 01.",
      "Attention please. Token GM-002, please proceed to Room 02.",
    ]);
    expect(acks).toEqual([
      ["ann-1", "STARTED"],
      ["ann-1", "COMPLETED"],
      ["ann-2", "STARTED"],
      ["ann-2", "COMPLETED"],
    ]);

    // Non-primary display never speaks (zone fencing)
    const secondary = new ZoneAudioQueue(mockProvider, () => {}, {
      isPrimaryAudio: false,
      audioEnabled: true,
    });
    expect(
      secondary.enqueue({
        announcementEventId: "ann-3",
        text: "Should stay silent",
        languageCode: "en-IN",
      }),
    ).toBe(false);
  });
});
