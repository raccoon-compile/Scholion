import { useState } from "react";

import type { DesktopClient } from "./api/desktop";
import type { Theme } from "./components/WorkspaceHeader";
import { ResearchAnchorReviewPanel } from "./ResearchAnchorReviewPanel";
import { ResearchSearchControlsPanel } from "./ResearchSearchControlsPanel";
import { ResearchWorkspace } from "./ResearchWorkspace";
import { CorpusAnalysisPanel } from "./CorpusAnalysisPanel";
import { NotebookPanel } from "./NotebookPanel";

interface ResearchWorkspaceWithAnchorReviewProps {
  client: DesktopClient;
  theme: Theme;
  onThemeChange: (theme: Theme) => void;
}

export function ResearchWorkspaceWithAnchorReview({
  client,
  theme,
  onThemeChange,
}: ResearchWorkspaceWithAnchorReviewProps) {
  const [workspaceRevision, setWorkspaceRevision] = useState(0);
  const researchChanged = () => setWorkspaceRevision((current) => current + 1);

  return (
    <>
      <ResearchWorkspace
        key={workspaceRevision}
        client={client}
        theme={theme}
        onThemeChange={onThemeChange}
      />
      <ResearchSearchControlsPanel
        client={client}
        revision={workspaceRevision}
        onResearchChanged={researchChanged}
      />
      <CorpusAnalysisPanel client={client} onResearchChanged={researchChanged} />
      <NotebookPanel client={client} />
      <ResearchAnchorReviewPanel
        client={client}
        onReanchored={researchChanged}
      />
    </>
  );
}
