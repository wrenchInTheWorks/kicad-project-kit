%% ===================================================================
%%  pascoe.cls  ·  M. Pascoe Document System
%%  Shared style for household sheets and project documents.
%%
%%  Engine:  XeLaTeX (tested). LuaLaTeX should also work, untested.
%%  Fonts:   IBM Plex Sans, Sans Condensed, Mono (SIL OFL), loaded by
%%           file name from the TeX tree (texmf/fonts/truetype/pascoe)
%%
%%  Options: a4paper (default) | a3paper | landscape
%%
%%  Title block (header = what the document is, footer = its state):
%%    \project{...}  \doctype{...}  \docnumber{...}
%%    \revision{...} \docdate{...}  \author{...}  \docstatus{draft}
%%    \title{...}    \subtitle{...} \lede{...}    \maketitle
%%
%%  Components:
%%    \badge{draft|review|released|active|superseded|must|should|could|wont}
%%    note / important / decision[ref]   (callout environments)
%%    checklist environment, \done for ticked items
%%    ptable{colspec} environment, \colhead, \theadrule, \rowrule,
%%      \totalrule, \refid, \overrun, \underrun
%%    \code{...}, \phasetracker{A,B,C}{current}
%%    pgfplots styles: pascoe bars, pascoe lines
%% ===================================================================
\NeedsTeXFormat{LaTeX2e}[2022/06/01]
\ProvidesClass{pascoe}[2026/10/16 v0.1 M. Pascoe document system]

\RequirePackage{iftex}
\RequireTUTeX   % stops with a clear message under pdfLaTeX

%% ---------- Options ------------------------------------------------
\newif\ifpc@landscape
\def\pc@paper{a4paper}
\DeclareOption{a4paper}{\def\pc@paper{a4paper}}
\DeclareOption{a3paper}{\def\pc@paper{a3paper}}
\DeclareOption{landscape}{\pc@landscapetrue}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

\LoadClass[10pt]{article}

%% ---------- Page ---------------------------------------------------
\RequirePackage{geometry}
\edef\pc@geom{\pc@paper,left=20mm,right=14mm,top=22mm,bottom=22mm,%
  headheight=14pt,headsep=7mm,footskip=11mm}
\expandafter\geometry\expandafter{\pc@geom}
\ifpc@landscape\geometry{landscape}\fi

%% ---------- Colour -------------------------------------------------
\RequirePackage[table]{xcolor}
\definecolor{pcred}{HTML}{8C2E2E}      % structural accent, data series 1
\definecolor{pcink}{HTML}{1B1919}      % text, heavy rules
\definecolor{pcredmid}{HTML}{B84040}   % block edges, minor accents
\definecolor{pcreddark}{HTML}{6B2222}  % text on red pale
\definecolor{pcredpale}{HTML}{F5EEED}  % fixed / important fills
\definecolor{pcmid}{HTML}{706B68}      % labels, captions
\definecolor{pcrule}{HTML}{D4CFCB}     % light rules
\definecolor{pcpaper}{HTML}{F7F5F3}    % neutral fills
\definecolor{pcochre}{HTML}{B8862F}    % data series 2 only

%% ---------- Fonts --------------------------------------------------
\RequirePackage{fontspec}
\defaultfontfeatures{Ligatures=TeX}
\setmainfont{IBMPlexSans}[Extension=.ttf, UprightFont=*-Regular,
  ItalicFont=*-Italic, BoldFont=*-SemiBold, BoldItalicFont=*-SemiBoldItalic]
\setsansfont{IBMPlexSans}[Extension=.ttf, UprightFont=*-Regular,
  ItalicFont=*-Italic, BoldFont=*-SemiBold, BoldItalicFont=*-SemiBoldItalic]
\setmonofont{IBMPlexMono}[Extension=.ttf, UprightFont=*-Regular,
  ItalicFont=*-Italic, BoldFont=*-Medium]
% Condensed: headings, labels, display
\newfontfamily\pccond{IBMPlexSansCondensed}[Extension=.ttf,
  UprightFont=*-Regular, BoldFont=*-Bold,
  FontFace={sb}{n}{*-SemiBold}, FontFace={mb}{n}{*-Medium}]
% Letter-spaced bold condensed for small caps labels and section titles
\newfontfamily\pccondwide{IBMPlexSansCondensed}[Extension=.ttf,
  UprightFont=*-Bold, LetterSpace=18]
\newfontfamily\pccondsec{IBMPlexSansCondensed}[Extension=.ttf,
  UprightFont=*-Bold, LetterSpace=12]
\DeclareRobustCommand\sbseries{\fontseries{sb}\selectfont}
\linespread{1.2}

\RequirePackage{microtype}
\RequirePackage{ragged2e}
\setlength\emergencystretch{3em}   % lets ragged lines break before code boxes
\setlength\parindent{0pt}
\setlength\parskip{1.6mm plus 0.6mm}
\AtBeginDocument{\RaggedRight\color{pcink}}

%% ---------- Small typographic helpers ------------------------------
\newcommand\pclabel[1]{\leavevmode{\pccondwide\fontsize{6.5}{8}\selectfont\color{pcmid}\MakeUppercase{#1}}}
\newcommand\code[1]{{\setlength\fboxsep{1.2pt}\setlength\fboxrule{0.4pt}%
  \fcolorbox{pcrule}{pcpaper}{\ttfamily\fontsize{8.3}{10}\selectfont\strut #1}}}
\newcommand\refid[1]{\leavevmode{\ttfamily\fontsize{8}{10}\selectfont\color{pcred}#1}}
\newcommand\overrun[1]{{\sbseries\color{pcred}#1}}
\newcommand\underrun[1]{{\color{pcmid}#1}}

%% ---------- Badges (status + priority) -----------------------------
\RequirePackage{tikz}
\tikzset{
  pc badge/.style={inner xsep=1.5mm, inner ysep=0.45mm, line width=0.6pt,
    text height=1.55ex, text depth=0.2ex,
    font=\pccondwide\fontsize{6.8}{8}\selectfont},
  pc badge/draft/.style={draw=pcmid, text=pcmid, dash pattern=on 1.3pt off 0.9pt},
  pc badge/review/.style={draw=pcred, text=pcred},
  pc badge/released/.style={draw=pcink, fill=pcink, text=white},
  pc badge/active/.style={draw=pcred, fill=pcred, text=white},   % living documents in use
  pc badge/superseded/.style={draw=pcrule, text=pcmid,
    path picture={\draw[pcmid, line width=0.5pt]
      ([xshift=1.2mm]path picture bounding box.west) --
      ([xshift=-1.2mm]path picture bounding box.east);}},
  pc badge/must/.style={draw=pcred, fill=pcred, text=white},
  pc badge/should/.style={draw=pcred, text=pcred},
  pc badge/could/.style={draw=pcmid, text=pcink},
  pc badge/wont/.style={draw=pcrule, text=pcmid},
}
\def\pc@bl@draft{DRAFT}      \def\pc@bl@review{REVIEW}
\def\pc@bl@released{RELEASED} \def\pc@bl@superseded{SUPERSEDED}
\def\pc@bl@active{ACTIVE}
\def\pc@bl@must{MUST}        \def\pc@bl@should{SHOULD}
\def\pc@bl@could{COULD}      \def\pc@bl@wont{WON'T}
\newcommand\badge[1]{\tikz[baseline=(pcb.base)]%
  \node[pc badge, pc badge/#1](pcb){\csname pc@bl@#1\endcsname};}

%% ---------- Document metadata --------------------------------------
\def\pc@project{}  \def\pc@doctype{}  \def\pc@docnumber{}
\def\pc@revision{A}  \def\pc@status{draft}
\edef\pc@date{\the\year-\two@digits{\the\month}-\two@digits{\the\day}}
\def\pc@subtitle{} \def\pc@lede{}
\newcommand\project[1]{\def\pc@project{#1}}
\newcommand\doctype[1]{\def\pc@doctype{#1}}
\newcommand\docnumber[1]{\def\pc@docnumber{#1}}
\newcommand\revision[1]{\def\pc@revision{#1}}
\newcommand\docdate[1]{\def\pc@date{#1}}
\newcommand\docstatus[1]{\def\pc@status{#1}}
\newcommand\subtitle[1]{\def\pc@subtitle{#1}}
\newcommand\lede[1]{\def\pc@lede{#1}}

%% ---------- Red bar on every page ----------------------------------
\AddToHook{shipout/background}{%
  \put(0,0){\raisebox{-\paperheight}[0pt][0pt]{\color{pcred}\rule{7mm}{\paperheight}}}}

%% ---------- Title block: header + footer ---------------------------
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\newcommand\pc@value[1]{{\pccond\sbseries\fontsize{10}{12}\selectfont#1}}
\newcommand\pc@field[2]{\pclabel{#1}\hspace{2.2mm}\pc@value{#2}}
\newcommand\pc@sep{\hspace{4.5mm}{\color{pcrule}\vrule width 0.5pt height 1.7ex depth 0.6ex}\hspace{4.5mm}}

\fancypagestyle{pascoe}{%
  \fancyhf{}%
  \fancyhead[L]{\pc@field{Project}{\pc@project}\pc@sep\pc@field{Document}{\pc@doctype}}%
  \fancyhead[R]{\pclabel{Doc No}\hspace{2.2mm}%
    {\ttfamily\fontsize{9}{11}\selectfont\color{pcred}\pc@docnumber}}%
  \fancyfoot[L]{\pc@field{Rev}{\textcolor{pcred}{\pc@revision}}\pc@sep
    \pc@field{Date}{\pc@date}\pc@sep
    \pc@field{Author}{\@author}\pc@sep
    \pclabel{Status}\hspace{2.2mm}\badge{\pc@status}}%
  \fancyfoot[R]{\pc@field{Page}{\thepage\ of \pageref*{LastPage}}}%
  \renewcommand\headrulewidth{0.5pt}%
  \renewcommand\headrule{{\color{pcrule}%
    \hrule\@height\headrulewidth\@width\headwidth\vskip-\headrulewidth}}%
  \renewcommand\footrulewidth{1.5pt}%
  \renewcommand\footruleskip{2.6mm}%
  \renewcommand\footrule{{\color{pcink}\vskip-\footruleskip\vskip-\footrulewidth
    \hrule\@width\headwidth\@height\footrulewidth\vskip\footruleskip}}%
}
\fancypagestyle{plain}{\pagestyle{pascoe}}
\pagestyle{pascoe}

%% ---------- Title ---------------------------------------------------
% \maketitle            two-line display title (documents, reports)
% \maketitle[compact]   one-line title (single-page sheets, household)
\def\pc@compactkw{compact}
\renewcommand\maketitle[1][]{\par
  \begingroup\RaggedRight\def\pc@arg{#1}%
  \ifx\pc@arg\pc@compactkw
    \leavevmode{\pccond\bfseries\fontsize{28}{30}\selectfont\MakeUppercase{\@title}%
      \ifx\pc@subtitle\@empty\else\ {\mdseries\color{pcred}\MakeUppercase{\pc@subtitle}}\fi\par}%
    \def\pc@ledegap{2mm}\def\pc@rulegap{3mm}%
  \else
    \leavevmode{\pccond\bfseries\fontsize{40}{36}\selectfont\MakeUppercase{\@title}\par
     \ifx\pc@subtitle\@empty\else
       \leavevmode{\mdseries\color{pcred}\MakeUppercase{\pc@subtitle}\par}\fi}%
    \def\pc@ledegap{4mm}\def\pc@rulegap{4.5mm}%
  \fi
  \ifx\pc@lede\@empty\else
    \vspace{\pc@ledegap}%
    \parbox{0.82\linewidth}{\RaggedRight\hyphenpenalty=10000
      \fontsize{11}{15.5}\selectfont\pc@lede}\par
  \fi
  \vspace{\pc@rulegap}{\color{pcink}\hrule height 2pt}\vspace{-1.5mm}%
  \endgroup}

%% ---------- Sections -----------------------------------------------
\RequirePackage{titlesec}
\setcounter{secnumdepth}{1}
\renewcommand\thesection{\two@digits{\value{section}}}
% Note: no bare \color in vertical mode inside these formats. A colour
% whatsit there creates a page-break point between heading and text.
\titleformat{\section}[block]
  {{\color{pcink}\titlerule[1.5pt]}\nobreak\vspace{1.6mm}\nobreak}
  {\pccond\bfseries\fontsize{10}{12}\selectfont\textcolor{pcred}{\thesection}}
  {3mm}
  {\pccondsec\fontsize{12}{14}\selectfont\MakeUppercase}
\titlespacing*{\section}{0pt}{7mm}{3mm}
\titleformat{\subsection}
  {\pccond\sbseries\fontsize{14}{17}\selectfont}{}{0pt}{}
\titlespacing*{\subsection}{0pt}{5mm}{1mm}
\titleformat{\subsubsection}
  {\pccondwide\fontsize{9}{11}\selectfont}{}{0pt}{\color{pcred}\MakeUppercase}
\titlespacing*{\subsubsection}{0pt}{4mm}{0.5mm}

%% ---------- Lists --------------------------------------------------
\RequirePackage{enumitem}
\setlist{itemsep=0.7mm, parsep=0pt, topsep=1mm}
\setlist[itemize,1]{label={\textcolor{pcred}{\rule[0.3ex]{1.6mm}{1.6mm}}},
  leftmargin=5.5mm, labelsep=2.6mm}
\setlist[itemize,2]{label={\textcolor{pcredmid}{\rule[0.45ex]{1.1mm}{1.1mm}}},
  leftmargin=5mm}
\newcommand\pc@twodigit[1]{\two@digits{#1}}
\newcommand\pctwodigit[1]{\expandafter\pc@twodigit\csname c@#1\endcsname}
\AddEnumerateCounter{\pctwodigit}{\pc@twodigit}{00}
\setlist[enumerate,1]{label={\pccond\bfseries\fontsize{9}{10}\selectfont\color{pcred}\pctwodigit*},
  leftmargin=6mm, labelsep=2mm, align=left}

% Checklist
\newcommand\pc@box{\tikz[baseline=0.25mm]\draw[pcink, line width=0.7pt] (0,0) rectangle (3.2mm,3.2mm);}
\newcommand\pc@ticked{\tikz[baseline=0.25mm]{\draw[pcink, line width=0.7pt] (0,0) rectangle (3.2mm,3.2mm);
  \draw[pcred, line width=1.2pt, line cap=round, line join=round] (0.7mm,1.7mm) -- (1.4mm,0.9mm) -- (2.6mm,2.5mm);}}
\newlist{checklist}{itemize}{1}
\setlist[checklist]{label=\pc@box, leftmargin=6.5mm, labelsep=2.5mm, itemsep=1.4mm}
\newcommand\done{\item[\pc@ticked]}

%% ---------- Callouts -----------------------------------------------
\RequirePackage[most]{tcolorbox}
\tcbset{pc callout/.style={enhanced, breakable, sharp corners,
  left=4mm, right=3mm, top=2mm, bottom=2.2mm, before skip=3mm, after skip=3mm,
  fontupper=\fontsize{9.5}{13.5}\selectfont}}
\newcommand\pc@calloutlabel[2]{{\pccondwide\fontsize{7}{9}\selectfont\color{#1}\MakeUppercase{#2}}}
\newtcolorbox{note}{pc callout, frame hidden, colback=pcpaper,
  borderline west={2.5pt}{0pt}{pcink},
  before upper={\pc@calloutlabel{pcink}{Note}\par\vspace{-0.6mm}}}
\newtcolorbox{important}{pc callout, frame hidden, colback=pcredpale, coltext=pcreddark,
  borderline west={2.5pt}{0pt}{pcredmid},
  before upper={\pc@calloutlabel{pcred}{Important}\par\vspace{-0.6mm}}}
\newtcolorbox{decision}[1][]{pc callout, colback=white, colframe=pcrule,
  boxrule=0.4pt, leftrule=0pt, borderline west={2.5pt}{0pt}{pcred},
  before upper={\pc@calloutlabel{pcred}{Decision}\hfill
    {\ttfamily\fontsize{7}{9}\selectfont\color{pcmid}#1}\par\vspace{-0.6mm}}}

%% ---------- Tables -------------------------------------------------
\RequirePackage{tabularx}
\RequirePackage{multicol}
\setlength\columnsep{8mm}
\RequirePackage{booktabs}
\newcommand\colhead[1]{\leavevmode{\pccondwide\fontsize{6.8}{8}\selectfont\color{pcmid}\MakeUppercase{#1}}}
\newcommand\theadrule{\arrayrulecolor{pcink}\specialrule{1.5pt}{0.8mm}{1.2mm}}
\newcommand\rowrule{\arrayrulecolor{pcrule}\specialrule{0.4pt}{1.1mm}{1.1mm}\arrayrulecolor{pcink}}
\newcommand\totalrule{\arrayrulecolor{pcink}\specialrule{1.5pt}{1.1mm}{1.3mm}}
\newcommand\total[1]{{\pccond\bfseries\fontsize{10}{12}\selectfont#1}}
\newenvironment{ptable}[1]
  {\par\vspace{1mm}\noindent\fontsize{9}{12}\selectfont
   \setlength\tabcolsep{1.8mm}%   Plex figures are tabular by default
   \renewcommand\arraystretch{1}\tabularx{\linewidth}{@{}#1@{}}}
  {\endtabularx\par}

\RequirePackage{caption}
\DeclareCaptionLabelFormat{pc}{\MakeUppercase{#1}~#2}
\DeclareCaptionFont{pclabel}{\pccondwide\color{pcink}}
\DeclareCaptionFont{pctext}{\fontsize{7.5}{10}\selectfont\color{pcmid}}
\captionsetup{labelformat=pc, labelfont=pclabel, font=pctext, labelsep=quad,
  justification=raggedright, singlelinecheck=false, skip=1.5mm}
\captionsetup[table]{position=below}
\captionsetup[figure]{name=Fig.}

%% ---------- Charts (pgfplots) --------------------------------------
\RequirePackage{pgfplots}
\pgfplotsset{compat=1.18}
\newcommand\pc@chartfont{\pccond\fontsize{7.5}{9}\selectfont}
\newcommand\chartfont{\pc@chartfont}   % for annotations inside charts
\pgfplotsset{
  pascoe/.style={
    width=\linewidth, height=52mm, scale only axis=false,
    axis x line*=bottom, axis y line*=left,
    x axis line style={pcink, line width=0.8pt, -},
    y axis line style={draw=none},
    major tick length=0pt, minor tick num=0,
    ymajorgrids, major grid style={pcrule, line width=0.4pt},
    tick label style={font=\pc@chartfont, text=pcmid},
    label style={font=\pc@chartfont, text=pcmid},
    title style={font=\pccond\bfseries\fontsize{9}{11}\selectfont, text=pcink,
      align=left, at={(0,1)}, anchor=south west, yshift=5.5mm, inner sep=0pt},
    legend style={draw=none, fill=none, font=\pc@chartfont, text=pcmid,
      legend columns=-1, at={(0,1)}, anchor=south west, yshift=0.8mm, inner sep=0pt,
      /tikz/every even column/.append style={column sep=4mm}},
    legend cell align=left,
    ymin=0, scaled ticks=false,
    % keep tick numbers in Plex, not the maths font
    /pgf/number format/assume math mode=true,
    /pgf/number format/1000 sep={,},
    xticklabel={\pgfmathprintnumber{\tick}},
    yticklabel={\pgfmathprintnumber{\tick}},
  },
  pascoe bars/.style={pascoe, ybar=0.5mm, bar width=3.6mm,
    enlarge x limits=0.14, area legend,
    cycle list={{fill=pcred, draw=none},{fill=pcochre, draw=none}}},
  pascoe lines/.style={pascoe,
    cycle list={
      {pcred, line width=1.5pt, mark=*, mark size=1.7pt,
        mark options={fill=pcred, draw=white, line width=0.8pt}},
      {pcochre, line width=1.5pt, mark=*, mark size=1.7pt,
        mark options={fill=pcochre, draw=white, line width=0.8pt}}}},
  pascoe ref/.style={pcink, line width=0.8pt, dash pattern=on 3pt off 2pt},
}

%% ---------- Project phase tracker ----------------------------------
% \phasetracker{Define,Develop,Verify,Deliver,Close}{3}
\newcommand\phasetracker[2]{\par\noindent
  \def\pc@n{0}\@for\pc@x:=#1\do{\edef\pc@n{\the\numexpr\pc@n+1}}%
  \begin{tikzpicture}
    \pgfmathsetlengthmacro\pc@w{(\linewidth-(\pc@n-1)*1mm)/\pc@n}
    \foreach \p [count=\i] in {#1}{
      \pgfmathsetlengthmacro\pc@x{(\i-1)*(\pc@w+1mm)}
      \ifnum\i<#2 \def\pc@bar{pcink}\def\pc@txt{pcink}\def\pc@tag{}\fi
      \ifnum\i=#2 \def\pc@bar{pcred}\def\pc@txt{pcred}\def\pc@tag{ · Current}%
        \fill[pcredpale] (\pc@x,0) rectangle ++(\pc@w,-10mm);\fi
      \ifnum\i>#2 \def\pc@bar{pcrule}\def\pc@txt{pcmid}\def\pc@tag{}\fi
      \fill[\pc@bar] (\pc@x,0) rectangle ++(\pc@w,-2.4pt);
      \node[anchor=north west, align=left, inner sep=0, text=\pc@txt]
        at ([xshift=2mm]\pc@x,-2.6mm)
        {{\pccondwide\fontsize{6.5}{8}\selectfont\two@digits{\i}\MakeUppercase{\pc@tag}}\\[0.5mm]
         {\pccond\bfseries\fontsize{10}{11}\selectfont\MakeUppercase{\p}}};
    }
  \end{tikzpicture}\par}

%% ---------- Links + PDF metadata (last) ----------------------------
\RequirePackage{hyperref}
\hypersetup{colorlinks, linkcolor=pcred, urlcolor=pcred, citecolor=pcred}
\AtBeginDocument{\hypersetup{pdftitle={\@title}, pdfauthor={\@author}}}

\endinput
