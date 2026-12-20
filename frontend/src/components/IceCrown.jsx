import React from "react";

// A small faceted ice sculpture for the membership pass.
export default function IceCrown() {
  return (
    <svg
      className="ice-crown"
      viewBox="0 0 288 156"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id="ice" x2=".4" y2="1">
          <stop stopColor="#beffff" />
          <stop offset=".32" stopColor="#78caff" />
          <stop offset=".68" stopColor="#4976ff" />
          <stop offset="1" stopColor="#6c57ef" />
        </linearGradient>
        <linearGradient id="facet" x1="0" y1="1" x2=".8" y2="0">
          <stop stopColor="#4731c4" />
          <stop offset=".42" stopColor="#396df5" />
          <stop offset="1" stopColor="#90fdff" />
        </linearGradient>
        <linearGradient id="gloss">
          <stop stopColor="#a9efff" />
          <stop offset=".19" stopColor="#567bff" />
          <stop offset=".53" stopColor="#b7fdff" />
          <stop offset=".86" stopColor="#6b8eff" />
          <stop offset="1" stopColor="#b990ff" />
        </linearGradient>
        <linearGradient id="rim" x2="0" y2="1">
          <stop stopColor="#eeeaff" />
          <stop offset=".34" stopColor="#abaaff" />
          <stop offset="1" stopColor="#5150dd" />
        </linearGradient>
        <radialGradient id="cast">
          <stop stopColor="#4762d8" stopOpacity=".33" />
          <stop offset="1" stopColor="#638ef5" stopOpacity="0" />
        </radialGradient>
        <path id="twinkle" d="M0-12Q1-1 9 0Q1 1 0 12Q-1 1-9 0Q-1-1 0-12" />
        <g id="side">
          <path fill="url(#facet)" d="M78 41 111 67 144 17 144 121 96 111Z" />
          <path fill="url(#ice)" d="M78 41 112 70 96 111Z" />
          <path fill="#f5ffff" d="M78 41 111 65 144 17 112 70Z" />
          <path fill="#2954df" d="M112 70 144 111 96 111Z" />
          <path fill="#74cbff" d="M78 41 94 93 96 111Z" />
          <path fill="url(#ice)" d="M78 41 108 96 96 111Z" />
          <path fill="#84f1ff" d="M144 17 112 70 139 46Z" />
          <path fill="#5471ff" d="M144 17 139 46 112 70 144 115Z" />
          <path fill="url(#ice)" d="M144 17 124 76 144 115Z" />
          <path fill="#affbff" d="M144 17 124 76 140 44Z" />
          <path fill="#3157e9" d="M144 115 124 76 112 70Z" />
          <path fill="#aeeaff" d="M112 70 96 111 110 80Z" />
          <path fill="#7396ff" d="M110 80 96 111 136 107Z" />
          <path fill="#ddffff" d="M78 41 85 51 89 68Z" />
        </g>
      </defs>
      <ellipse cx="144" cy="138" rx="70" ry="8" fill="url(#cast)" />
      <g className="ice-float">
        <g transform="rotate(-7 144 75)">
          <path
            d="M95 57 108 39 127 62 173 54 184 38 198 58 175 91H111Z"
            fill="url(#rim)"
          />
          <use href="#side" />
          <use
            href="#side"
            transform="translate(288) scale(-1 1)"
            style={{ filter: "hue-rotate(13deg)" }}
          />
          <path fill="url(#facet)" d="M144 17V115L164 76Z" />
          <path
            fill="url(#facet)"
            d="M93 101Q144 116 195 101L191 117Q151 132 97 117Z"
          />
          <path
            fill="url(#gloss)"
            d="M93 99Q144 114 195 99L193 104Q144 118 95 104Z"
          />
          <path
            stroke="#e1ffff"
            strokeWidth="1.6"
            d="M94 100Q144 115 194 100"
            fill="none"
          />
          <path
            fill="url(#gloss)"
            d="M96 113Q144 127 192 113L190 120Q144 133 98 120Z"
          />
          <path
            fill="#3431ba"
            opacity=".7"
            d="M98 120Q144 133 190 120Q144 139 98 120"
          />
          <path fill="#4740d8" d="m144 62 17 21-17 23-17-23Z" />
          <path fill="white" d="m144 61 15 21-15 21-15-21Z" />
          <path fill="#c0edff" d="m144 63 13 19-13 18-13-18Z" />
          <path fill="#7db6ff" d="m144 63 13 19h-13Z" />
          <path fill="#7768fa" d="m131 82 13 18v-18Z" />
          <use href="#twinkle" x="144" y="82" fill="white" />
          <use
            href="#twinkle"
            transform="translate(104 57) scale(.7)"
            fill="#fff"
          />
          <use
            href="#twinkle"
            transform="translate(202 58) scale(.85)"
            fill="#fff"
          />
          <use
            href="#twinkle"
            transform="translate(156 117) scale(.7)"
            fill="white"
          />
        </g>
      </g>
      <g fill="#769bfa">
        {[
          [50, 81, 0.75],
          [193, 15, 0.5],
          [239, 82, 0.85],
          [88, 24, 0.36],
          [218, 111, 0.38],
        ].map(([x, y, s]) => (
          <use
            key={x}
            href="#twinkle"
            transform={`translate(${x} ${y}) scale(${s})`}
          />
        ))}
      </g>
      <g fill="white">
        <use href="#twinkle" x="71" y="107" />
        <use href="#twinkle" x="240" y="43" />
        <use href="#twinkle" x="119" y="20" />
      </g>
    </svg>
  );
}
