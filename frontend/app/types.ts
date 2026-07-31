export interface CreativePlan {
  title: string;
  concept: string;
  targetAudience: string;
  aesthetic: {
    colorPalette: string[];
    visualVibe: string;
    lighting: string;
  };
  hooks: string[];
  storyboard: Array<{
    shot: number;
    description: string;
    duration: string;
    angle: string;
  }>;
  music: {
    genre: string;
    tempo: string;
    vibe: string;
  };
  platformTips: {
    instagram: string;
    tiktok: string;
  };
}

export interface FrameAnalysis {
  frame: number;
  composition?: string;
  lighting?: string;
  story_progression?: string;
  consistency_with_previous?: string;
  issues?: string[];
  raw?: string;
}

export interface VideoAnalysis {
  hook_strength: string;
  story_arc: string;
  visual_consistency: string;
  pacing: string;
  top_issues: string[];
  improvements: string[];
  publish_ready: boolean;
}

export interface DirectorReview {
  scores: {
    composition: string;
    lighting: string;
    hook: string;
    pacing: string;
  };
  feedback: {
    whatIsWorking: string;
    areasToImprove: string;
    directorNotes: string;
  };
  captions: Array<{
    text: string;
    vibe: string;
  }>;
  hashtags: string[];
  postingStrategy: {
    bestTime: string;
    rationale: string;
  };
  trendInsights?: string | null;
  videoAnalysis?: VideoAnalysis | null;
  frameAnalysis?: FrameAnalysis[] | null;
}
