import cloudForestIllustration from "../../assets/editorial/cloud-forest.svg";
import nightTransitIllustration from "../../assets/editorial/night-transit.svg";
import riverAtlasIllustration from "../../assets/editorial/river-atlas.svg";
import tidalLabIllustration from "../../assets/editorial/tidal-lab.svg";
import type {
  ArticleDetail,
  ContentVersion,
  Cover,
  SourceSummary,
  Topic,
} from "../../contracts/article";
import type { FeedItem, FeedSnapshot } from "../../contracts/feed";

const DICTIONARY_VERSION = "reader-fixtures-2026-10";
const ARTICLE_PREFIX = "10000000-0000-4000-8000-";
const VERSION_PREFIX = "20000000-0000-4000-8000-";
const CONTENT_PREFIX = "30000000-0000-4000-8000-";
const SOURCE_PREFIX = "40000000-0000-4000-8000-";
const MEDIA_PREFIX = "60000000-0000-4000-8000-";

function fixedId(prefix: string, sequence: number): string {
  return `${prefix}${String(sequence).padStart(12, "0")}`;
}

function topic(code: string, label: string): Topic {
  return { code, label, dictionary_version: DICTIONARY_VERSION };
}

const TOPICS = {
  science: topic("science", "Science"),
  technology: topic("technology", "Technology"),
  culture: topic("culture", "Culture"),
  climate: topic("climate", "Climate"),
  cities: topic("cities", "Cities"),
};

const SOURCES = {
  northfield: {
    id: fixedId(SOURCE_PREFIX, 1),
    name: "Northfield Review (Fictional)",
    language: "en",
    availability: "available",
  },
  atlas: {
    id: fixedId(SOURCE_PREFIX, 2),
    name: "Atlas Notebook (Fictional)",
    language: "en",
    availability: "available",
  },
  civic: {
    id: fixedId(SOURCE_PREFIX, 3),
    name: "Civic Wire (Fictional)",
    language: "en",
    availability: "available",
  },
  archive: {
    id: fixedId(SOURCE_PREFIX, 4),
    name: "Harbor Archive (Fictional)",
    language: "en",
    availability: "unavailable",
  },
} satisfies Record<string, SourceSummary>;

function cover(
  sequence: number,
  url: string,
  alt: string,
  availability = "available",
): Cover {
  return {
    media_id: fixedId(MEDIA_PREFIX, sequence),
    url,
    alt,
    credit: "Original local editorial illustration; fictional scene",
    availability,
  };
}

interface ContentOptions {
  scope?: ContentVersion["scope"];
  availability?: ContentVersion["availability"];
  retention_until?: ContentVersion["retention_until"];
}

function contentVersion(
  sequence: number,
  paragraphs: string[],
  options: ContentOptions = {},
): ContentVersion {
  const availability = options.availability ?? "available";
  return {
    id: fixedId(CONTENT_PREFIX, sequence),
    scope: options.scope ?? "full",
    availability,
    blocks:
      availability === "available"
        ? paragraphs.map((text, index) => ({
            block_id: `p${String(index + 1).padStart(3, "0")}`,
            kind: "paragraph",
            text,
            media_id: null,
          }))
        : [],
    retention_until: options.retention_until ?? null,
  };
}

type ArticleSeed = Omit<
  ArticleDetail,
  "article_id" | "article_version_id" | "viewer_state"
> & {
  is_read?: boolean;
};

function article(sequence: number, seed: ArticleSeed): ArticleDetail {
  const { is_read = false, ...articleSeed } = seed;
  return {
    ...articleSeed,
    article_id: fixedId(ARTICLE_PREFIX, sequence),
    article_version_id: fixedId(VERSION_PREFIX, sequence),
    viewer_state: {
      is_read,
      is_favorited: false,
      is_disliked: false,
      has_note: false,
    },
  };
}

export const ARTICLE_DETAILS: ArticleDetail[] = [
  article(1, {
    title: "Fictional Tidal Laboratory Publishes a Community Energy Study",
    summary:
      "An invented coastal cooperative shares a small, clearly fictional tidal-energy pilot.",
    topic: TOPICS.science,
    sources: [SOURCES.northfield],
    published_at: "2026-10-24T07:30:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-24T07:45:00Z",
    content_kind: "image_article",
    cover: cover(
      1,
      tidalLabIllustration,
      "Abstract waves and an invented tidal research station",
    ),
    availability: "active",
    author: "Mara Ellison (fictional)",
    original_links: [
      {
        source_id: SOURCES.northfield.id,
        url: "https://example.invalid/northfield/tidal-study",
      },
    ],
    content_versions: [
      contentVersion(1, [
        "In this fictional report, the Northfield tidal cooperative publishes results from a small demonstration project.",
        "The invented researchers describe a year of community observations and emphasize that the figures are illustrative, not real-world findings.",
        "A second fictional newsroom independently examines the same study in a related report.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(2, {
    title:
      "Fictional Night Bus Cooperative Tests a Passenger-Designed Timetable",
    summary:
      "A made-up transit group explains how residents redesigned an imaginary late-night route.",
    topic: TOPICS.cities,
    sources: [SOURCES.civic],
    published_at: "2026-10-24T06:50:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-24T07:05:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "active",
    author: "Jon Bell (fictional)",
    original_links: [
      {
        source_id: SOURCES.civic.id,
        url: "https://example.invalid/civic/night-bus",
      },
    ],
    content_versions: [
      contentVersion(2, [
        "The fictional Lantern City bus cooperative has drafted a timetable around an invented series of passenger workshops.",
        "Organizers in this demonstration story say the next step is a limited trial rather than a citywide promise.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(3, {
    title: "Fictional Cloud Forest Volunteers Publish Undated Field Notes",
    summary:
      "The source supplied no publication date; these invented notes retain that uncertainty.",
    topic: TOPICS.science,
    sources: [SOURCES.atlas],
    published_at: null,
    date_quality: "missing",
    first_seen_at: "2026-10-24T06:20:00Z",
    content_kind: "image_article",
    cover: cover(
      3,
      cloudForestIllustration,
      "Abstract trees and mist for an invented field notebook",
    ),
    availability: "active",
    author: null,
    original_links: [
      {
        source_id: SOURCES.atlas.id,
        url: "https://example.invalid/atlas/cloud-forest-notes",
      },
    ],
    content_versions: [
      contentVersion(3, [
        "These fictional field notes intentionally have no known publication date.",
        "The first-seen timestamp records only when this demonstration catalog encountered the item.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(4, {
    title: "Fictional Mobile Library Opens a Weekend Repair Desk",
    summary: null,
    topic: TOPICS.culture,
    sources: [SOURCES.northfield, SOURCES.civic],
    published_at: "2026-10-23T18:10:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-23T18:30:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "active",
    author: "Ari Vale (fictional)",
    original_links: [
      {
        source_id: SOURCES.northfield.id,
        url: "https://example.invalid/northfield/repair-library",
      },
      {
        source_id: SOURCES.civic.id,
        url: "https://example.invalid/civic/mobile-library",
      },
    ],
    content_versions: [
      contentVersion(4, [
        "An invented mobile library adds a repair desk to its weekend programme.",
        "The source supplied no summary, so the reader interface presents the available title and body without inventing one.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(5, {
    title: "Fictional Rooftop Garden Network Maps Summer Shade",
    summary:
      "The cover URL is intentionally unavailable so the image-error state can be tested.",
    topic: TOPICS.climate,
    sources: [SOURCES.civic],
    published_at: "2026-10-23T15:40:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-23T16:00:00Z",
    content_kind: "image_article",
    cover: cover(
      5,
      "/src/assets/editorial/unavailable-cover.svg",
      "Unavailable fictional rooftop garden illustration",
      "unavailable",
    ),
    availability: "active",
    author: "Noah Green (fictional)",
    original_links: [
      {
        source_id: SOURCES.civic.id,
        url: "https://example.invalid/civic/rooftop-shade",
      },
    ],
    content_versions: [
      contentVersion(5, [
        "This fictional garden network maps shade across an invented group of rooftops.",
        "Its illustration is deliberately unavailable; the written report remains readable.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(6, {
    title: "Fictional Tool Library Announces a Video Tour Placeholder",
    summary:
      "Only a video capability placeholder is supplied; no playback or video understanding is claimed.",
    topic: TOPICS.technology,
    sources: [SOURCES.northfield],
    published_at: "2026-10-23T12:00:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-23T12:20:00Z",
    content_kind: "video_link",
    cover: null,
    availability: "active",
    video_reference: { capability: "placeholder" },
    author: null,
    original_links: [
      {
        source_id: SOURCES.northfield.id,
        url: "https://example.invalid/northfield/tool-library-video",
      },
    ],
    content_versions: [
      contentVersion(
        6,
        [
          "The fictional source provides only this short description and a video placeholder.",
        ],
        { scope: "summary" },
      ),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(7, {
    title: "Fictional River Classroom Shares an External Video Link",
    summary:
      "An external link is identified without claiming embedded playback or analysis of its contents.",
    topic: TOPICS.science,
    sources: [SOURCES.atlas],
    published_at: "2026-10-22T16:20:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-22T16:45:00Z",
    content_kind: "video_link",
    cover: null,
    availability: "active",
    video_reference: {
      capability: "external_link",
      url: "https://example.invalid/atlas/river-classroom-video",
    },
    author: "Leah Rivers (fictional)",
    original_links: [
      {
        source_id: SOURCES.atlas.id,
        url: "https://example.invalid/atlas/river-classroom",
      },
    ],
    content_versions: [
      contentVersion(
        7,
        [
          "This invented river classroom entry supplies a brief description and an external video reference.",
        ],
        { scope: "partial" },
      ),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(8, {
    title: "Fictional Independent Report Examines the Tidal Study Methods",
    summary:
      "A separate invented newsroom reports on the same fictional study with its own methods focus.",
    topic: TOPICS.science,
    sources: [SOURCES.atlas],
    published_at: "2026-10-24T05:30:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-24T05:50:00Z",
    content_kind: "image_article",
    cover: cover(
      8,
      riverAtlasIllustration,
      "Abstract river atlas for an independent fictional report",
    ),
    availability: "active",
    author: "Sam Orbit (fictional)",
    original_links: [
      {
        source_id: SOURCES.atlas.id,
        url: "https://example.invalid/atlas/tidal-methods",
      },
    ],
    content_versions: [
      contentVersion(8, [
        "This independent fictional report considers how the invented tidal study was designed.",
        "It is a similar report, not a claim of event clustering, corroboration, or fact-checking.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(9, {
    title: "Fictional Community Radio Archive Completes Its Index",
    summary: "This item begins read for the fixed demonstration reader.",
    topic: TOPICS.culture,
    sources: [SOURCES.northfield],
    published_at: "2026-10-21T11:00:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-21T11:15:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "active",
    is_read: true,
    author: "Robin Wave (fictional)",
    original_links: [
      {
        source_id: SOURCES.northfield.id,
        url: "https://example.invalid/northfield/radio-index",
      },
    ],
    content_versions: [
      contentVersion(9, [
        "The fictional community radio archive finishes an index of invented programmes.",
        "The fixed reader has already opened this item; read does not mean finished or liked.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
  article(10, {
    title: "Fictional Withdrawn Market Day Announcement",
    summary:
      "Minimal metadata remains to demonstrate a withdrawn article without restoring its body.",
    topic: TOPICS.cities,
    sources: [SOURCES.civic],
    published_at: "2026-10-20T09:00:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-20T09:10:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "withdrawn",
    author: null,
    original_links: [
      {
        source_id: SOURCES.civic.id,
        url: "https://example.invalid/civic/withdrawn-market-day",
      },
    ],
    content_versions: [contentVersion(10, [], { availability: "removed" })],
    allowed_actions: [],
  }),
  article(11, {
    title: "Fictional Harbor Materials Retention Notice",
    summary:
      "The article record exists, but its retained reading material has expired.",
    topic: TOPICS.culture,
    sources: [SOURCES.archive],
    published_at: "2026-10-19T08:00:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-19T08:15:00Z",
    content_kind: "text_article",
    cover: null,
    availability: "unavailable",
    author: null,
    original_links: [
      {
        source_id: SOURCES.archive.id,
        url: "https://example.invalid/archive/retention-notice",
      },
    ],
    content_versions: [
      contentVersion(11, [], {
        availability: "expired",
        retention_until: "2026-10-20T00:00:00Z",
      }),
    ],
    allowed_actions: [],
  }),
  article(12, {
    title: "Fictional Ferry Terminals Add a Quiet Wayfinding Pilot",
    summary:
      "An invented wayfinding trial closes the fixed catalog and uses an original local illustration.",
    topic: TOPICS.technology,
    sources: [SOURCES.civic],
    published_at: "2026-10-18T14:00:00Z",
    date_quality: "valid",
    first_seen_at: "2026-10-18T14:20:00Z",
    content_kind: "image_article",
    cover: cover(
      12,
      nightTransitIllustration,
      "Geometric night transport for an invented wayfinding pilot",
    ),
    availability: "active",
    author: "Iris North (fictional)",
    original_links: [
      {
        source_id: SOURCES.civic.id,
        url: "https://example.invalid/civic/quiet-wayfinding",
      },
    ],
    content_versions: [
      contentVersion(12, [
        "Fictional ferry terminals are testing a quiet wayfinding system designed for an imaginary passenger survey.",
        "The illustration is a local editorial composition, not a photograph of the invented terminals.",
      ]),
    ],
    allowed_actions: ["detail_open"],
  }),
];

function feedItems(
  sequences: number[],
  explorationRank: number | null = null,
): FeedItem[] {
  return sequences.map((sequence, index) => {
    const rank = index + 1;
    const exploring = rank === explorationRank;
    return {
      rank,
      article: ARTICLE_DETAILS[sequence - 1],
      reasons: [
        {
          code: exploring ? "diversity_exploration" : "matched_topic",
          message: exploring
            ? "Example reason: a cross-topic exploration slot."
            : "Example reason: matched to the fixed demonstration topic profile.",
          basis: {
            example: true,
            topic: ARTICLE_DETAILS[sequence - 1].topic?.code ?? null,
          },
        },
      ],
    };
  });
}

export const PERSONAL_SNAPSHOTS: FeedSnapshot[] = [
  {
    snapshot_id: "70000000-0000-4000-8000-000000000001",
    state: "succeeded",
    generated_at: "2026-10-24T08:00:00Z",
    profile_revision: 7,
    profile_outdated: false,
    algorithm: "fixed-hybrid-v1",
    data_digest: "reader-fixture-personal-a",
    items: feedItems([1, 2, 3, 4, 5, 6, 8, 12], 4),
    next_cursor: null,
    has_more: false,
    unread_exhausted: false,
    warnings: [],
  },
  {
    snapshot_id: "70000000-0000-4000-8000-000000000002",
    state: "succeeded",
    generated_at: "2026-10-24T09:00:00Z",
    profile_revision: 8,
    profile_outdated: false,
    algorithm: "fixed-hybrid-v1",
    data_digest: "reader-fixture-personal-b",
    items: feedItems([12, 8, 2, 7, 1, 4, 3, 6], 4),
    next_cursor: null,
    has_more: false,
    unread_exhausted: false,
    warnings: [],
  },
];

export const WORLD_SNAPSHOT: FeedSnapshot = {
  snapshot_id: "70000000-0000-4000-8000-000000000003",
  state: "succeeded",
  generated_at: "2026-10-24T08:30:00Z",
  profile_revision: 0,
  profile_outdated: false,
  algorithm: "fixed-editorial-curation-v1",
  data_digest: "reader-fixture-world",
  items: feedItems([8, 1, 2, 6, 5, 9, 3, 4, 7, 12]).map((item) => ({
    ...item,
    reasons: [
      {
        code: "editorial_selection",
        message: "Example reason: selected for the fictional world briefing.",
        basis: { example: true },
      },
    ],
  })),
  next_cursor: null,
  has_more: false,
  unread_exhausted: false,
  warnings: [],
};
