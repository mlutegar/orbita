import React from 'react'
import {
  Smartphone, Laptop, Monitor, Rocket, Bug, Wrench, FlaskConical, FilePen, Search, GitBranch, GitMerge,
  GitPullRequest, Lightbulb, Hammer, Play, MessageSquare, Sparkles, Zap, Terminal, Code, FileText, ListChecks,
  CheckCheck, RefreshCw, Shield, Bot, Brain, Target, Flag, Bookmark, Star, Heart, Flame, Package, Database, Globe,
  Server, Cloud, Upload, Download, Eye, Pencil, Eraser, BookOpen, ScrollText, Gauge, ClipboardList, Layers, Palette,
  Send, Languages, Scale, Compass, Puzzle, Boxes,
} from 'lucide-react'
import { ICON_STROKE, ICON_SIZES } from './Icon'

// P44 — seletor de ícones lucide dos Quick Prompts. A chave gravada é o nome lucide em kebab-case.
export const QP_ICONS = {
  'message-square': MessageSquare, smartphone: Smartphone, laptop: Laptop, monitor: Monitor, rocket: Rocket,
  bug: Bug, wrench: Wrench, 'flask-conical': FlaskConical, 'file-pen': FilePen, search: Search,
  'git-branch': GitBranch, 'git-merge': GitMerge, 'git-pull-request': GitPullRequest, lightbulb: Lightbulb,
  hammer: Hammer, play: Play, sparkles: Sparkles, zap: Zap, terminal: Terminal, code: Code, 'file-text': FileText,
  'list-checks': ListChecks, 'check-check': CheckCheck, 'refresh-cw': RefreshCw, shield: Shield, bot: Bot,
  brain: Brain, target: Target, flag: Flag, bookmark: Bookmark, star: Star, heart: Heart, flame: Flame,
  package: Package, database: Database, globe: Globe, server: Server, cloud: Cloud, upload: Upload,
  download: Download, eye: Eye, pencil: Pencil, eraser: Eraser, 'book-open': BookOpen, 'scroll-text': ScrollText,
  gauge: Gauge, 'clipboard-list': ClipboardList, layers: Layers, palette: Palette, send: Send,
  languages: Languages, scale: Scale, compass: Compass, puzzle: Puzzle, boxes: Boxes,
}

export default function QpIcon({ name, size = 'md', className = '', style }) {
  const Cmp = QP_ICONS[name] || MessageSquare
  const px = typeof size === 'number' ? size : (ICON_SIZES[size] || ICON_SIZES.md)
  return <Cmp size={px} strokeWidth={ICON_STROKE} className={`ic ${className}`.trim()} style={style} aria-hidden="true" data-icon={name} />
}
