export type LevelObject = {
  id: string;
  level_id: string;
  label: string;
  color_name: string | null;
  display_name: string;
  confidence: number;
  bbox: number[];
  mask_url: string | null;
  mask_polygon: number[][];
  area_ratio: number;
  is_active: boolean;
  created_at: string;
};

export type Level = {
  id: string;
  user_id: string;
  title: string;
  image_url: string;
  image_width: number;
  image_height: number;
  status: "processing" | "ready" | "failed" | "stopped";
  processing_stage: string;
  processing_progress: number;
  processing_message: string;
  processing_done: number;
  processing_total: number;
  requested_segments: number;
  process_all_segments: boolean;
  processing_stop_requested: boolean;
  processing_keep_partial: boolean;
  created_at: string;
  objects: LevelObject[];
};

export type User = {
  id: string;
  username: string;
  created_at: string;
};

export type GameSession = {
  id: string;
  user_id: string;
  level_id: string;
  score: number;
  found_count: number;
  mistakes_count: number;
  duration_seconds: number;
  status: "active" | "completed" | "abandoned";
  object_order: string[];
  current_index: number;
  created_at: string;
  finished_at: string | null;
  current_object: LevelObject | null;
};

export type ClickResult = {
  hit: boolean;
  completed: boolean;
  score: number;
  found_count: number;
  mistakes_count: number;
  next_object: LevelObject | null;
};

export type Stats = {
  levels_count: number;
  ready_levels_count: number;
  completed_sessions_count: number;
  total_score: number;
  total_found_objects: number;
};

export type LeaderboardRow = {
  user_id: string;
  username: string;
  total_found_objects: number;
  total_score: number;
  completed_levels_count: number;
};
