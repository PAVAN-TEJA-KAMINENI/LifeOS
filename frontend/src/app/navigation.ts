import {
  Activity,
  CheckSquare2,
  FileText,
  LayoutDashboard,
  Layers3,
  Settings,
  ShieldCheck,
} from "lucide-react";

export const navigation = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Documents", path: "/documents", icon: FileText },
  { label: "Obligations", path: "/obligations", icon: ShieldCheck },
  { label: "Assets", path: "/assets", icon: Layers3 },
  { label: "Actions", path: "/actions", icon: CheckSquare2 },
  { label: "Activity", path: "/activity", icon: Activity },
  { label: "Settings", path: "/settings", icon: Settings },
] as const;
