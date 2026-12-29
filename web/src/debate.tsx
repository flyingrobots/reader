import { useState } from "react";
import { Button } from "./components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "./components/ui/collapsible";
import { Eye, EyeOff, MessageCircle } from "lucide-react";

type Item = {
  view: string;
  label: string;
  path: string;
  seat?: string;
  round?: number;
  title?: string;
  description?: string;
  quote?: string;
  kicker?: string;
  arc?: string[][];
  draft?: boolean;
};
type Edition = {
  title: string;
  date: string;
  headline: string;
  summary: string;
  items: Item[];
  seats: { id: string; name: string; model: string }[];
  cases: string[][];
  questions: { label: string; text: string; answers: string[] }[];
};
type Props = {
  edition: Edition;
  item: Item;
  go: (item: Item) => void;
  hidden: boolean;
  toggle: () => void;
  chat: () => void;
  mask: (text: string) => string;
};
const tabs = [
  ["front", "Front page"],
  ["timeline", "Timeline"],
  ["compare", "Compare"],
  ["ruling", "Ruling"],
  ["replay", "Replay"],
  ["profiles", "Profiles"],
];

export function Commentary({ note }: { note: string[] }) {
  return (
    <Collapsible className="debate-note relative font-sans text-sm text-primary leading-relaxed my-3 lg:my-0 lg:[&>button]:absolute lg:[&>button]:right-[calc(100%+6px)] lg:[&>button]:top-0 lg:[&>button]:size-8 lg:[&>button]:p-0">
      <CollapsibleTrigger render={<Button size="sm" variant="outline" />}>
        <MessageCircle />{" "}
        <span className="lg:sr-only">Editor’s commentary</span>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <strong>{note[0]}</strong>
        <p>{note[1]}</p>
      </CollapsibleContent>
    </Collapsible>
  );
}

function Comparison({ edition, mask }: Props) {
  const [index, pick] = useState(0),
    [pair, change] = useState([0, 1]);
  const question = edition.questions[index];
  if (!question) return null;
  return (
    <section>
      <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
        {edition.questions.map(({ label }, i) => (
          <Button
            size="sm"
            key={label}
            variant={i === index ? "default" : "ghost"}
            aria-pressed={i === index}
            onClick={() => pick(i)}
          >
            {mask(label)}
          </Button>
        ))}
      </div>
      <h3 className="font-serif text-3xl leading-tight tracking-tight my-4">
        {mask(question.text)}
      </h3>
      <div className="debate-pair grid md:grid-cols-2 gap-6 my-5 py-3 border-b border-border [&_p]:font-serif [&_p]:text-xl [&_p]:leading-normal">
        {pair.map((seat, j) => (
          <section key={j}>
            <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
              {edition.seats.map(({ id }, i) => (
                <Button
                  key={id}
                  size="sm"
                  variant={seat === i ? "default" : "outline"}
                  aria-pressed={seat === i}
                  onClick={() => {
                    const next = [...pair];
                    if (pair[1 - j] === i) next[1 - j] = seat;
                    next[j] = i;
                    change(next);
                  }}
                >
                  Seat {mask(id)}
                </Button>
              ))}
            </div>
            <p>{mask(question.answers[seat] || "")}</p>
          </section>
        ))}
      </div>
    </section>
  );
}

export function Debate(props: Props) {
  const { edition: e, item, go, hidden, toggle, chat, mask } = props;
  const choices = e.items.filter((i) => i.view === item.view);
  const option = (i: Item, label = i.label) => (
    <Button
      key={e.items.indexOf(i)}
      size="sm"
      variant={i === item ? "default" : "outline"}
      aria-pressed={i === item}
      onClick={() => go(i)}
    >
      {mask(label)}
    </Button>
  );
  const timeline = item.view === "timeline",
    profile = item.view === "profiles";
  const seat = e.seats.find((s) => s.id === item.seat);
  return (
    <section
      className="debate mx-auto w-[92%] max-w-[1120px] pt-6 text-foreground font-sans text-[15px] leading-relaxed wrap-anywhere max-sm:w-[88%] [&_small]:text-xs [&_small]:font-mono [&_small]:text-primary [&_small]:uppercase"
      aria-label="Debate edition"
    >
      <nav
        className="flex items-center gap-1.5 flex-wrap justify-start sm:justify-center border-b border-border pb-4 mb-4"
        aria-label="Debate views"
      >
        {tabs.map(([view, label]) => {
          const first = e.items.find((i) => i.view === view);
          return first ? (
            <Button
              key={view}
              size="sm"
              variant={view === item.view ? "secondary" : "ghost"}
              aria-pressed={view === item.view}
              onClick={() => go(first)}
            >
              {label}
            </Button>
          ) : null;
        })}
        <Button size="sm" variant="ghost" onClick={toggle}>
          {hidden ? <Eye /> : <EyeOff />}
          {hidden ? "Reveal" : "Hide"} identities
        </Button>
        <Button
          size="sm"
          variant="ghost"
          title={
            e.items.some(
              (i) => i.view === "ruling" && i.label === "Council report",
            )
              ? "Chat about the council report"
              : "Chat about this article"
          }
          onClick={chat}
        >
          <MessageCircle />
          Ask the librarians
        </Button>
      </nav>
      <div className="debate-date flex justify-between items-center gap-2 flex-wrap mt-5 mb-2 font-mono text-xs uppercase tracking-widest font-semibold text-primary">
        Reader · Special edition <span>{mask(e.date)}</span>
      </div>
      {item.view === "front" ? (
        <>
          <h1 className="font-serif text-center text-[clamp(48px,10vw,136px)] font-bold leading-none tracking-tight border-y-4 border-double border-foreground pt-4 pb-1">
            {mask(e.title)}
          </h1>
          <div className="debate-lead grid md:grid-cols-2 gap-x-10 my-5 py-3 border-b border-border [&_p]:font-serif [&_p]:text-xl [&_p]:leading-normal">
            <div>
              <h2 className="font-serif text-[clamp(36px,4.3vw,65px)] leading-none tracking-tight my-4 font-semibold">
                {mask(e.headline)}
              </h2>
              <p>{mask(e.summary)}</p>
            </div>
            <Engraving />
          </div>
          <small>Opinion</small>
        </>
      ) : (
        <h2 className="font-serif text-[clamp(36px,4.3vw,65px)] leading-none tracking-tight my-4 font-semibold">
          {mask(e.title)} · {tabs.find((t) => t[0] === item.view)?.[1]}
        </h2>
      )}
      {timeline ? (
        <div className="debate-map">
          <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
            {choices.filter((i) => !i.seat).map((i) => option(i))}
          </div>
          {e.seats.map((s) => (
            <div
              key={s.id}
              className="debate-track grid grid-cols-4 gap-2 sm:gap-8 items-center my-3 relative before:absolute before:left-1/4 before:right-0 before:h-px before:bg-border [&_button]:relative"
            >
              <b>{hidden ? "Seat " + mask(s.id) : s.name}</b>
              {choices
                .filter((i) => i.seat === s.id && !i.draft)
                .map((i) => option(i))}
            </div>
          ))}
          {item.seat && (
            <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
              {choices
                .filter(
                  (i) =>
                    i.draft && i.seat === item.seat && i.round === item.round,
                )
                .map((i) => option(i))}
            </div>
          )}
        </div>
      ) : (
        <>
          {item.view === "compare" && (
            <>
              <Comparison {...props} />
              <small>Full submission</small>
            </>
          )}
          <div className="debate-options my-3 flex items-center gap-1.5 flex-wrap [&_button]:h-auto [&_button]:whitespace-normal">
            {choices.map((i) => option(i))}
          </div>
        </>
      )}
      {item.view === "ruling" && (
        <div className="debate-findings my-4 flex flex-wrap gap-1.5 [&_button]:h-auto [&_button]:whitespace-normal [&_button]:text-left">
          {e.cases.map(([id, label, code, problem, response]) => (
            <Collapsible key={code + label}>
              <CollapsibleTrigger render={<Button variant="ghost" size="sm" />}>
                {mask(id)} · {mask(label)}
              </CollapsibleTrigger>
              <CollapsibleContent>
                <p>{mask(problem)}</p>
                <strong>{mask(response)}</strong>
              </CollapsibleContent>
            </Collapsible>
          ))}
        </div>
      )}
      {profile && seat && !hidden && (
        <small>
          {seat.name} · {seat.model}
        </small>
      )}
      {item.kicker && <small>{mask(item.kicker)}</small>}
      {item.title && (
        <h3 className="font-serif text-3xl leading-tight tracking-tight my-4">
          {mask(item.title)}
        </h3>
      )}
      {item.quote && (
        <blockquote className="font-serif text-3xl italic leading-tight my-4 text-primary">
          {mask(item.quote)}
        </blockquote>
      )}
      {item.description && <p>{mask(item.description)}</p>}
      {item.arc && (
        <div className="debate-arc grid grid-cols-[repeat(auto-fit,minmax(165px,1fr))] gap-5 my-5 [&_section]:border-t-2 [&_section]:border-primary [&_section]:pt-2">
          {item.arc.map(([title, text]) => (
            <section key={title}>
              <b>{mask(title)}</b>
              <p>{mask(text)}</p>
            </section>
          ))}
        </div>
      )}
    </section>
  );
}
function Engraving() {
  return (
    <svg
      className="debate-engraving block w-full max-w-[460px] place-self-center"
      viewBox="0 0 450 280"
      role="img"
      aria-label="An engraving of two divergent paper records above the same stack of pages"
    >
      <defs>
        <pattern
          id="debate-hatch"
          width="4"
          height="4"
          patternUnits="userSpaceOnUse"
          patternTransform="rotate(34)"
        >
          <path d="M0 0V4" stroke="#39352d" strokeWidth="1.5" />
        </pattern>
      </defs>
      <circle cx="229" cy="127" r="108" fill="#a33d25" />
      {Array.from({ length: 39 }, (_, n) => (
        <path
          key={n}
          d={"M5 " + (39 + 5 * n) + "H445"}
          stroke="#fcf6e4"
          opacity=".55"
        />
      ))}
      <path d="M10 213l211-48 213 59-222 50z" fill="url(#debate-hatch)" />
      {[0, 1, 2, 3, 4, 5, 6].map((n) => (
        <path
          key={n}
          d={"M46 " + (205 - n * 5) + "l184 -60 171 56 -182 60z"}
          stroke="#28291f"
          fill={n === 6 ? "#ded6c1" : "#fbf5e6"}
          strokeWidth="2"
        />
      ))}
      <path
        d="M46 175L219 231L401 171L401 203L219 261L46 205Z"
        fill="url(#debate-hatch)"
      />
      {[0, 1].map((n) => (
        <g key={n} transform={n ? "translate(453,0) scale(-1,1)" : ""}>
          <path
            d="M222 223Q179 165 59 179L15 88Q130 61 216 151Z"
            fill="#fcf6e8"
            stroke="#292821"
            strokeWidth="2.7"
          />
          {Array.from({ length: 18 }, (_, i) => (
            <path
              key={i}
              d={
                "M" +
                (27 + i * 2) +
                " " +
                (96 + 4 * i) +
                "Q140 " +
                (65 + i * 4.8) +
                " 211 " +
                (154 + i * 3.3)
              }
              fill="none"
              stroke="#34352f"
              strokeWidth={i < 3 ? 2.9 : 1.2}
            />
          ))}
          <path
            d="M221 213Q174 139 79 141L77 37Q162 44 199 117Z"
            fill="#fcf6e8"
            stroke="#22231c"
            strokeWidth="2.3"
          />
          {Array.from({ length: 16 }, (_, i) => (
            <path
              key={i}
              d={
                "M86 " +
                (50 + 5.3 * i) +
                " Q150 " +
                (53 + 5 * i) +
                " " +
                (189 + i) +
                " " +
                (119 + i * 4.5)
              }
              fill="none"
              stroke="#33342e"
              strokeWidth={i === 1 ? 4 : 1.45}
            />
          ))}
        </g>
      ))}
      <path
        d="M223 220V93M205 113l18-20 18 20"
        stroke="#fdf4dd"
        fill="none"
        strokeWidth="3"
      />
    </svg>
  );
}
