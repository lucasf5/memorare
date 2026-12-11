/** Shapes returned by the Memorare API. Field names mirror the Python schemas. */

export type CardStateCode = 0 | 1 | 2 | 3;
export type Grade = 1 | 2 | 3 | 4;

export interface Deck {
  id: number;
  name: string;
  description: string;
  total: number;
  due: number;
  new: number;
  created_at: string;
}

export interface Card {
  id: number;
  deck_id: number;
  front: string;
  back: string;
  tags: string[];
  state: CardStateCode;
  due: string;
  reps: number;
  lapses: number;
  stability: number;
  difficulty: number;
}

export interface Intervals {
  again: number;
  hard: number;
  good: number;
  easy: number;
}

export interface QueueItem {
  card: Card;
  intervals: Intervals;
}

export interface Queue {
  items: QueueItem[];
  remaining: number;
}

export interface ImportResult {
  imported: number;
  errors: { row: number; message: string }[];
}

export interface DayCount {
  date: string;
  count: number;
}

export interface Stats {
  reviews_by_day: DayCount[];
  forecast: DayCount[];
  retention: number | null;
  reviews_30d: number;
  cards_by_state: Record<'new' | 'learning' | 'review' | 'relearning', number>;
  total_cards: number;
}
