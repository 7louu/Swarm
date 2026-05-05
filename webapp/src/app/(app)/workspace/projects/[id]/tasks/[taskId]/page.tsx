"use client";

import { use } from "react";

import { TaskDetail } from "@/features/projects/components/task-detail";

export default function TaskDetailPage({
  params,
}: {
  params: Promise<{ id: string; taskId: string }>;
}) {
  const { taskId } = use(params);
  return <TaskDetail idOrKey={taskId} />;
}
