import React from 'react'
import {
  Settings, Palette, Brain, Layers, Folder, FolderOpen, RefreshCw, Bell, HardDrive, Stethoscope, User, Users,
  Smartphone, Menu, Sun, Moon, Factory, MessageSquare, KeyRound, LogOut, WifiOff, Globe, Plug, Laptop, Monitor,
  Pencil, Trash2, Eraser, Copy, Pin, Tag, Upload, Download, Paperclip, Search, Link as LinkIcon, Mic, Shuffle,
  Undo2, ExternalLink, Play, Star, Eye, EyeOff, Plus, X, XCircle, Check, CheckCircle2, AlertTriangle, Ban,
  HelpCircle, CheckSquare, Square, ArrowUp, ArrowDown, ArrowLeft, ScrollText, Library, Clock, FileText, FilePen,
  Image as ImageIcon, FileArchive, Package, Bookmark, Target, Bot, Coins, BarChart3, Zap, Sparkles, Lock, Snail,
  OctagonX, Flag, PartyPopper, Lightbulb, Wrench, Ghost, ChevronUp, Database, Circle, Loader2, Bug, Rocket,
  FlaskConical, Flame, Scale, Send, Info, ChevronDown, ChevronRight, Diamond, CircleDot, Pause, SkipForward,
  Timer, Power, Code, CornerDownLeft,
} from 'lucide-react'
import { iconNameFor } from '../utils/iconMap'

/**
 * P41 — ícone único da interface (lucide-react).
 *   <Icon name="settings" size="md" />
 * `name` aceita a chave do ícone ou, por compatibilidade, o próprio emoji salvo.
 * Tamanhos: sm 14 · md 16 · lg 20. Traço 1.75. Cor = currentColor (segue o tema claro/escuro).
 * Estados: working (gira devagar), done (✓ verde), error/fail (vermelho), warn (âmbar), dot-* (bolinhas).
 */
export const ICON_SIZES = { sm: 14, md: 16, lg: 20 }
export const ICON_STROKE = 1.75

// chave → [componente, classe de cor/estado, preenchido?]
const REG = {
  settings: [Settings], palette: [Palette], brain: [Brain], layers: [Layers], folder: [Folder], 'folder-open': [FolderOpen],
  refresh: [RefreshCw], bell: [Bell], drive: [HardDrive], stethoscope: [Stethoscope], user: [User], users: [Users],
  phone: [Smartphone], menu: [Menu], sun: [Sun], moon: [Moon], factory: [Factory], chat: [MessageSquare],
  key: [KeyRound], logout: [LogOut], offline: [WifiOff], globe: [Globe], plug: [Plug], laptop: [Laptop],
  monitor: [Monitor], edit: [Pencil], trash: [Trash2], eraser: [Eraser], copy: [Copy], pin: [Pin], tag: [Tag],
  upload: [Upload], download: [Download], clip: [Paperclip], search: [Search], link: [LinkIcon], mic: [Mic],
  shuffle: [Shuffle], undo: [Undo2], external: [ExternalLink], play: [Play, '', true], star: [Star],
  'star-fill': [Star, 'ic-star', true], eye: [Eye], 'eye-off': [EyeOff], plus: [Plus], x: [X],
  fail: [X, 'ic-err'], error: [XCircle, 'ic-err'], check: [Check], done: [CheckCircle2, 'ic-ok'],
  warn: [AlertTriangle, 'ic-warn'], blocked: [Ban, 'ic-err'], help: [HelpCircle, 'ic-muted'],
  checked: [CheckSquare], unchecked: [Square], 'arrow-up': [ArrowUp], 'arrow-down': [ArrowDown],
  'arrow-left': [ArrowLeft], scroll: [ScrollText], library: [Library], clock: [Clock, 'ic-muted'], file: [FileText],
  note: [FilePen], image: [ImageIcon], archive: [FileArchive], package: [Package], bookmark: [Bookmark],
  target: [Target], bot: [Bot], coins: [Coins], chart: [BarChart3], zap: [Zap], sparkles: [Sparkles], lock: [Lock],
  snail: [Snail], stop: [OctagonX, 'ic-err'], flag: [Flag], party: [PartyPopper], idea: [Lightbulb], wrench: [Wrench],
  ghost: [Ghost], 'chevron-up': [ChevronUp], database: [Database],
  dot: [Circle, 'ic-dot', true], 'dot-ok': [Circle, 'ic-dot ic-ok', true], 'dot-err': [Circle, 'ic-dot ic-err', true],
  'dot-idle': [Circle, 'ic-dot ic-muted', true],
  working: [Loader2, 'ic-spin'], bug: [Bug], rocket: [Rocket], flask: [FlaskConical], flame: [Flame], scale: [Scale],
  send: [Send], info: [Info], 'chevron-down': [ChevronDown], 'chevron-right': [ChevronRight], diamond: [Diamond],
  'circle-dot': [CircleDot], 'stop-sq': [Square, '', true], pause: [Pause], skip: [SkipForward], timer: [Timer],
  power: [Power], code: [Code], enter: [CornerDownLeft],
}

export function resolveIconName(name) {
  if (!name) return null
  if (REG[name]) return name
  return iconNameFor(name)
}

/** Texto vindo do servidor que começa com emoji (ex.: mensagens do sistema): o emoji inicial vira ícone. */
export function IconText({ text }) {
  const s = String(text ?? '')
  const m = s.match(/^(\p{Extended_Pictographic}\uFE0F?)\s*/u)
  const key = m && resolveIconName(m[1])
  if (!key) return <>{s}</>
  return <><Icon name={key} />{' '}{s.slice(m[0].length)}</>
}

export default function Icon({ name, size = 'md', spin, className = '', title, style }) {
  const key = resolveIconName(name)
  const entry = key && REG[key]
  if (!entry) return null
  const [Cmp, cls = '', filled] = entry
  const px = typeof size === 'number' ? size : (ICON_SIZES[size] || ICON_SIZES.md)
  const px2 = (key.startsWith('dot') ? Math.round(px * 0.6) : px)
  return (
    <Cmp
      size={px2} strokeWidth={ICON_STROKE}
      className={`ic ${cls} ${spin ? 'ic-spin' : ''} ${className}`.replace(/\s+/g, ' ').trim()}
      fill={filled ? 'currentColor' : 'none'}
      aria-hidden={title ? undefined : true} aria-label={title} role={title ? 'img' : undefined}
      style={style} data-icon={key}
    />
  )
}
