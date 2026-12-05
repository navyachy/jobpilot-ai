import type { CSSProperties } from "react";

const COURSE = "M120 170 C 260 170, 300 96, 440 96 S 640 150, 760 150 S 960 60, 1080 60";

const WAYPOINTS = [
    { x: 120, y: 170, name: "Saved", note: "Roles worth a closer look", delay: "0s" },
    { x: 440, y: 96, name: "Applied", note: "Sent, with the resume you used", delay: "0.8s" },
    { x: 760, y: 150, name: "Interview", note: "Rounds, dates and prep", delay: "1.6s" },
    { x: 1080, y: 60, name: "Offer", note: "Your decision, on your terms", delay: "2.4s" },
];

const PLANE =
    "M14 0 L6 -2.2 L-1 -2.2 L-7 -11 L-10.5 -11 L-6.5 -2.2 L-11 -2.2 L-14 -6 L-16 -6 " +
    "L-14.5 0 L-16 6 L-14 6 L-11 2.2 L-6.5 2.2 L-10.5 11 L-7 11 L-1 2.2 L6 2.2 Z";

export default function RouteChart() {
    return (
        <div className="route-wrap">
            <svg className="route" viewBox="0 0 1200 250" role="img" aria-labelledby="route-title">
                <title id="route-title">
                    A job search drawn as a flight route through four waypoints: saved, applied,
                    interview and offer.
                </title>
                <path className="route-ghost" d={COURSE} />
                <path className="route-line" d={COURSE} pathLength={1} />
                {WAYPOINTS.map((wp) => (
                    <g key={wp.name} className="wp" style={{ "--delay": wp.delay } as CSSProperties}>
                        <circle className="wp-ring" cx={wp.x} cy={wp.y} r={13} />
                        <circle className="wp-dot" cx={wp.x} cy={wp.y} r={4.5} />
                        <text className="wp-name" x={wp.x} y={wp.y + 46} textAnchor="middle">
                            {wp.name}
                        </text>
                        <text className="wp-note" x={wp.x} y={wp.y + 70} textAnchor="middle">
                            {wp.note}
                        </text>
                    </g>
                ))}
                <g className="route-plane-group">
                    <path className="route-plane" d={PLANE} />
                    <animateMotion dur="2.4s" fill="freeze" rotate="auto" path={COURSE} />
                    <animate
                        attributeName="opacity"
                        values="1;1;0"
                        keyTimes="0;0.88;1"
                        dur="2.4s"
                        fill="freeze"
                    />
                </g>
            </svg>
        </div>
    );
}