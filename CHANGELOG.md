# Changelog

## [1.3.0](https://github.com/runkids/agents-context-router/compare/v1.2.0...v1.3.0) (2027-01-01)


### Features

* **router:** flag heading-only topics and kernel overlap ([#177](https://github.com/runkids/agents-context-router/issues/177)) ([9af9e22](https://github.com/runkids/agents-context-router/commit/9af9e2281b40693b10df1d7d81017dd499e05035))

## [1.2.0](https://github.com/runkids/agents-context-router/compare/v1.1.0...v1.2.0) (2027-01-01)


### Features

* **router:** audit coverage and explain search and packing decisions ([#174](https://github.com/runkids/agents-context-router/issues/174)) ([305b5b6](https://github.com/runkids/agents-context-router/commit/305b5b6b92a32dfe6d718fc58ddbe9339e6659b4))
* **router:** audit scoped overrides and reference links across routed sections ([#176](https://github.com/runkids/agents-context-router/issues/176)) ([e6c9ea6](https://github.com/runkids/agents-context-router/commit/e6c9ea60db2619a321efbbfe361beac88cb2124d))

## [1.1.0](https://github.com/runkids/agents-context-router/compare/v1.0.2...v1.1.0) (2026-12-31)


### Features

* **router:** verify required instructions and pack locally ranked topics ([#172](https://github.com/runkids/agents-context-router/issues/172)) ([90bf4d2](https://github.com/runkids/agents-context-router/commit/90bf4d2811a339c2155125c034cd2615b4f0a5e2))

## [1.0.2](https://github.com/runkids/agents-context-router/compare/v1.0.1...v1.0.2) (2026-12-29)


### Bug Fixes

* **skill:** require explicit invocation and reuse existing guides ([#170](https://github.com/runkids/agents-context-router/issues/170)) ([9771df7](https://github.com/runkids/agents-context-router/commit/9771df7d0c970b83cf9a84fea424e9e6349c3e80))

## [1.0.1](https://github.com/runkids/agents-context-router/compare/v1.0.0...v1.0.1) (2026-12-28)


### Bug Fixes

* check more Markdown paths and suggest topic and heading spellings ([#168](https://github.com/runkids/agents-context-router/issues/168)) ([32fd6a5](https://github.com/runkids/agents-context-router/commit/32fd6a5a9855581d1ae985971245fd9132698e6f))
* keep topic listings on one line and ignore examples in Markdown lists ([#165](https://github.com/runkids/agents-context-router/issues/165)) ([bd3114f](https://github.com/runkids/agents-context-router/commit/bd3114f6e9bf1f9b71e0dcd3ffa3f15d03498307)), closes [#84](https://github.com/runkids/agents-context-router/issues/84) [#87](https://github.com/runkids/agents-context-router/issues/87)
* match history paths and identify repeated sources over budget ([#169](https://github.com/runkids/agents-context-router/issues/169)) ([01c81e8](https://github.com/runkids/agents-context-router/commit/01c81e81584027fb1880a259749f8de45a741a91))

## [1.0.0](https://github.com/runkids/agents-context-router/compare/v0.8.0...v1.0.0) (2026-12-27)


### ⚠ BREAKING CHANGES

* The active router drops mounts, indexed pages, optional warnings and strict mode, Markdown link checks and compaction, OKF exemptions, usage logs, JSON output, previews and deduplication. Review CI and configuration with the [migration guide](https://github.com/runkids/agents-context-router/blob/v1.0.0/skills/agents-context-router/references/migration.md) before replacing a copied router.
* The extra warnings proposed during this cycle were also retired before release ([#72](https://github.com/runkids/agents-context-router/issues/72)) ([90868b2](https://github.com/runkids/agents-context-router/commit/90868b211aedd2cfe649beeb587d2e15533cd4b4))

### Features

* simplify context routing around one project and four operations ([#162](https://github.com/runkids/agents-context-router/issues/162)) ([43af69e](https://github.com/runkids/agents-context-router/commit/43af69e9290a9364d3f3080ea5a565aff8ec4013))


### Bug Fixes

* follow Markdown blocks when selecting headings and report config errors in one line ([#68](https://github.com/runkids/agents-context-router/issues/68)) ([f7a0c4a](https://github.com/runkids/agents-context-router/commit/f7a0c4ab31d3279a4e7f78d6ac236eb8df982763))
* make the router script executable ([#148](https://github.com/runkids/agents-context-router/issues/148)) ([6972fa6](https://github.com/runkids/agents-context-router/commit/6972fa685e916ddfd7e6e800b08a64e14044805a))
* normalize project paths in check, add --help and fix the Codex install ([#69](https://github.com/runkids/agents-context-router/issues/69)) ([59e3e19](https://github.com/runkids/agents-context-router/commit/59e3e190615cb9f5dd6ff24cda61c50d94331606))
* restore heading speed and correct whitespace handling ([#140](https://github.com/runkids/agents-context-router/issues/140)) ([de95ed9](https://github.com/runkids/agents-context-router/commit/de95ed9df2205b08be2d328eacaaf0cbcf410da7))
* clarify the setup and maintenance guidance ([#70](https://github.com/runkids/agents-context-router/issues/70)) ([9a9aeec](https://github.com/runkids/agents-context-router/commit/9a9aeec6fc07066dca35ae8230d6ed8fc5b7ecb7))


### Documentation

* identify the stable 1.0 router in the migration guide ([#163](https://github.com/runkids/agents-context-router/issues/163)) ([7f1c92e](https://github.com/runkids/agents-context-router/commit/7f1c92e1abda70486581ef4731b4c369edbd2f8f))

## [0.8.0](https://github.com/runkids/agents-context-router/compare/v0.7.0...v0.8.0) (2026-12-25)


### Features

* add a DeepSeek Harness bundle for the skill ([#38](https://github.com/runkids/agents-context-router/issues/38)) ([f342571](https://github.com/runkids/agents-context-router/commit/f3425715f77ea6ab5bae2b14e0b4aad2a567a354)), closes [#37](https://github.com/runkids/agents-context-router/issues/37)
* add a native Oh My Pi plugin catalog ([#34](https://github.com/runkids/agents-context-router/issues/34)) ([2ceb6ce](https://github.com/runkids/agents-context-router/commit/2ceb6cefced2a241e7491aa79d7f735ac3e619c8)), closes [#33](https://github.com/runkids/agents-context-router/issues/33)
* add an OpenCode plugin that registers the skill ([#36](https://github.com/runkids/agents-context-router/issues/36)) ([36393fd](https://github.com/runkids/agents-context-router/commit/36393fd4c254a842ec0c08a1738b341f09c28386)), closes [#35](https://github.com/runkids/agents-context-router/issues/35)
* add an opt-in AI_CONTEXT_LOG record of topic loads ([#43](https://github.com/runkids/agents-context-router/issues/43)) ([534d839](https://github.com/runkids/agents-context-router/commit/534d8392cf8f46d8fba0b85ecc2cc56c032b0fd3)), closes [#42](https://github.com/runkids/agents-context-router/issues/42)
* **check:** add opt-in warnings for old sources, dead backticked paths and repeated lines ([#44](https://github.com/runkids/agents-context-router/issues/44)) ([863d19f](https://github.com/runkids/agents-context-router/commit/863d19ffba96b4cc0c93ecfbcc82b9cc3ee7b2b2)), closes [#41](https://github.com/runkids/agents-context-router/issues/41)
* find topics by searching their routed sections ([#51](https://github.com/runkids/agents-context-router/issues/51)) ([c710420](https://github.com/runkids/agents-context-router/commit/c7104208174c394aac6c9b6f7cd6417a99405500)), closes [#47](https://github.com/runkids/agents-context-router/issues/47)
* preview source ranges and combined bytes before loading topics ([#52](https://github.com/runkids/agents-context-router/issues/52)) ([1a5465c](https://github.com/runkids/agents-context-router/commit/1a5465c757f72e96016b9922f17141d4331dfe5b)), closes [#48](https://github.com/runkids/agents-context-router/issues/48)


### Bug Fixes

* **check:** validate relative Markdown links in root instructions ([#50](https://github.com/runkids/agents-context-router/issues/50)) ([2fde338](https://github.com/runkids/agents-context-router/commit/2fde3385596b85c2ce02e954987bdca766b685ee)), closes [#46](https://github.com/runkids/agents-context-router/issues/46)
* keep literal hashes and ignore inactive headings when selecting sections ([#49](https://github.com/runkids/agents-context-router/issues/49)) ([6695e3b](https://github.com/runkids/agents-context-router/commit/6695e3bfb80e3391bc9bbd22360061877d05c0cb)), closes [#45](https://github.com/runkids/agents-context-router/issues/45)

## [0.7.0](https://github.com/runkids/agents-context-router/compare/v0.6.0...v0.7.0) (2026-12-02)


### Features

* add --json output to check and list ([#30](https://github.com/runkids/agents-context-router/issues/30)) ([9621afa](https://github.com/runkids/agents-context-router/commit/9621afa3d9ba6a3bf01246b8d8fc8be101ed6ace))

## [0.6.0](https://github.com/runkids/agents-context-router/compare/v0.5.0...v0.6.0) (2026-11-25)


### Features

* fall back to the page frontmatter description in list ([#25](https://github.com/runkids/agents-context-router/issues/25)) ([42cd1b1](https://github.com/runkids/agents-context-router/commit/42cd1b17b058c0a3ff73a5358e8bb8b1fa18fc02))
* opt in to exempting OKF reserved pages from orphan checks ([#24](https://github.com/runkids/agents-context-router/issues/24)) ([94eaf48](https://github.com/runkids/agents-context-router/commit/94eaf48d15df99b3b4663e6e5811093a3b88016d))

## [0.5.0](https://github.com/runkids/agents-context-router/compare/v0.4.0...v0.5.0) (2026-11-20)


### Features

* opt in to printing self-named path links once ([#22](https://github.com/runkids/agents-context-router/issues/22)) ([e44a3e8](https://github.com/runkids/agents-context-router/commit/e44a3e8593b3a8966c76a37f791a69f46ec30729)), closes [#21](https://github.com/runkids/agents-context-router/issues/21)
* opt in to stripping frontmatter from printed sources ([#20](https://github.com/runkids/agents-context-router/issues/20)) ([0c5fdc7](https://github.com/runkids/agents-context-router/commit/0c5fdc771b00c82ff090ab932ce311ab49855f85))

## [0.4.0](https://github.com/runkids/agents-context-router/compare/v0.3.0...v0.4.0) (2026-11-14)


### Features

* opt in to exact-source reuse across topics ([#18](https://github.com/runkids/agents-context-router/issues/18)) ([70a474a](https://github.com/runkids/agents-context-router/commit/70a474a0b18a3a36248dfa596b1dd7358d9b10f6))
* opt in to frontmatter-aware heading selection ([#17](https://github.com/runkids/agents-context-router/issues/17)) ([45d66b2](https://github.com/runkids/agents-context-router/commit/45d66b2777b2f0fbd444da4502d9729c2253fbdf))


### Bug Fixes

* keep routed maintenance evidence-aware and scoped ([#16](https://github.com/runkids/agents-context-router/issues/16)) ([0974df6](https://github.com/runkids/agents-context-router/commit/0974df66c898432f6fec599935d46546ac8de4f1))

## [0.3.0](https://github.com/runkids/agents-context-router/compare/v0.2.1...v0.3.0) (2026-11-14)


### Features

* mount contained router roots as namespaced topics ([#14](https://github.com/runkids/agents-context-router/issues/14)) ([9415c33](https://github.com/runkids/agents-context-router/commit/9415c33476ec89543031a9f8a8438cfccb0657ee))


### Bug Fixes

* show configured roots in the mount overlap diagnostic ([d6f8140](https://github.com/runkids/agents-context-router/commit/d6f8140136b89efa4ee6e351ad1358495b31f94d))

## [0.2.1](https://github.com/runkids/agents-context-router/compare/v0.2.0...v0.2.1) (2026-10-29)


### Bug Fixes

* **check:** keep the enclosing list item when a line dedents ([#11](https://github.com/runkids/agents-context-router/issues/11)) ([ab98bd3](https://github.com/runkids/agents-context-router/commit/ab98bd3b790f93313d098c7276e24b7bae7cd831))

## [0.2.0](https://github.com/runkids/agents-context-router/compare/v0.1.1...v0.2.0) (2026-10-29)


### Features

* let check skip bulky directories ([b421c23](https://github.com/runkids/agents-context-router/commit/b421c23429dddd38b88a301191030466c850774f))


### Bug Fixes

* respect skipped files on the path to a nested wiki
* keep walking the path to a nested wiki ([6be83de](https://github.com/runkids/agents-context-router/commit/6be83deb6a473173654dbcde25548ba840a2c348))


### Performance Improvements

* skip directories no indexed pattern can reach ([56054f5](https://github.com/runkids/agents-context-router/commit/56054f5cadd1cffa283fcff221749dbf89d84ba8))

## [0.1.1](https://github.com/runkids/agents-context-router/compare/v0.1.0...v0.1.1) (2026-10-29)


### Bug Fixes

* find the repo when the script runs through a symlink ([a9c7cca](https://github.com/runkids/agents-context-router/commit/a9c7cca38932ad8cdb2c453a12c82bf74d2798d6))

## 0.1.0 (2026-10-29)


### Features

* add agents-context-router skill ([544a210](https://github.com/runkids/agents-context-router/commit/544a2104cfecd5d4a5fc9e992b14b2992a5b143d))
* add Claude and Codex plugin install paths ([037f16b](https://github.com/runkids/agents-context-router/commit/037f16b6dc1be9d4506839b737a6e46b9fd01435))
* add Pi, Hermes, Kimi, Muse and Cursor plugin manifests ([33e4c4e](https://github.com/runkids/agents-context-router/commit/33e4c4ee632b9d889d43153671bf431766868606))
* add the Codex plugin manifest ([e7d6d37](https://github.com/runkids/agents-context-router/commit/e7d6d37f85d98dbb44cfd2e4e037e0a592668860))
* add versioned releases and maintainer skills ([4d9287d](https://github.com/runkids/agents-context-router/commit/4d9287d062a753984dbaf9f47e9146bb57d94374))
* check indexed pages outside the wiki ([59dbd5a](https://github.com/runkids/agents-context-router/commit/59dbd5ab25090dadf9cc4d29bbb75ab4a66c0e50))
* **check:** detect undiscoverable indexed pages ([ca0c95e](https://github.com/runkids/agents-context-router/commit/ca0c95ee21fd2d205695b45dc95e6cc35a700ebb))
* **check:** validate relative Markdown file links ([632f7f8](https://github.com/runkids/agents-context-router/commit/632f7f8f5d41d03de465f2d33d7c8f1b498a287d))
* support shared router config and unrouted globs ([3600d35](https://github.com/runkids/agents-context-router/commit/3600d3532be8128564a9a0c6d2b50219b694354b))
* support shared router installs and unrouted globs ([6c45ec5](https://github.com/runkids/agents-context-router/commit/6c45ec5e836c24e64e995f0afc0962062071769f))


### Bug Fixes

* catch broken relative Markdown file links ([b0a90d1](https://github.com/runkids/agents-context-router/commit/b0a90d130c87dbe5e8e71cf635a11997e04fe5d4))
* **check:** bind Markdown blocks to their containing scope ([5775145](https://github.com/runkids/agents-context-router/commit/57751454b381a32d0ad30de826d291a336707751))
* **check:** cover block boundaries and invalid wiki inputs ([1501710](https://github.com/runkids/agents-context-router/commit/1501710a70e83145431d03afe276f6a1edcdd4d4))
* **check:** handle Markdown contexts and source aliases ([7181d20](https://github.com/runkids/agents-context-router/commit/7181d208318b7fc6add1d31810827f1cec22f61f))
* **check:** measure container indentation in columns ([842f8d5](https://github.com/runkids/agents-context-router/commit/842f8d50090a041e0cdb8ae71ffb2bd588e02f18))
* **check:** resolve inline Markdown tokens in source order ([e07e3ea](https://github.com/runkids/agents-context-router/commit/e07e3eab51f809e4385b0bd5127f51051e2ea3fd))
* **check:** respect Markdown block and container boundaries ([aa7a470](https://github.com/runkids/agents-context-router/commit/aa7a470f81fe216f88c7dffe8dd147becd923901))
* **check:** scan indexed pages across repository directories ([da3f3a2](https://github.com/runkids/agents-context-router/commit/da3f3a26ff76b5ed7ed600e450f406fe812e5e0f))
* **check:** validate links in indexed pages ([a5dee97](https://github.com/runkids/agents-context-router/commit/a5dee973771243a564dbbccfab944abace4d5e51))
* honor unrouted globs for indexed pages ([b0508dc](https://github.com/runkids/agents-context-router/commit/b0508dc7d0ab972db55eae59f5570b1c0a97766d))
* make ai-context.py work on Windows consoles and paths ([1bca50a](https://github.com/runkids/agents-context-router/commit/1bca50a698cf791afd9695e7d7b3071cf93022be))
* normalize walked paths in the orphan check ([26c0b40](https://github.com/runkids/agents-context-router/commit/26c0b4020269ba0597ce94f441137573691cf55d))
* normalize Windows router diagnostic paths ([8a74d2c](https://github.com/runkids/agents-context-router/commit/8a74d2c4a8ba0e99dbdd5a3bfefda2805a6de7ca))
* pick a working Python command on Windows and encode stderr as UTF-8 ([593f1f2](https://github.com/runkids/agents-context-router/commit/593f1f2b3f58f66a980f84cf423fd6db9a14af90))
* preserve shared-install behavior in link checks ([c156896](https://github.com/runkids/agents-context-router/commit/c156896cffe281803d8183d538dc5f5af74b4ff9))
* **router:** bound ordered list marker digits ([8d4c586](https://github.com/runkids/agents-context-router/commit/8d4c586e3d731cdb2a29d2fe9612df99e2abec90))
* **router:** decode markdown entities and nested quotes ([e6772c9](https://github.com/runkids/agents-context-router/commit/e6772c9afe64be8b1c18819a8e02f19c5a67107a))
* **router:** handle list padding html and wiki aliases ([457ff6a](https://github.com/runkids/agents-context-router/commit/457ff6abd3a498a1b11931285dc3307e2a8903de))
* **router:** parse nested list fences and escaped labels ([7ff2309](https://github.com/runkids/agents-context-router/commit/7ff2309610b136f188b0f87aa1b5ae173c7472a7))
* **router:** parse same-line nested list markers ([0de27ba](https://github.com/runkids/agents-context-router/commit/0de27bab41ff734c839c65b813fb0b974f02295a))
* **router:** preserve heading fences and tighten link tests ([8b32e7d](https://github.com/runkids/agents-context-router/commit/8b32e7db9758e96501fd1133e4f8e349eee17979))
* **router:** preserve lazy links and bound definition scans ([a1ec846](https://github.com/runkids/agents-context-router/commit/a1ec84671ed23cf6ce9bcabc942dba656a6bd948))
* **router:** preserve lazy list paragraph links ([1af45d9](https://github.com/runkids/agents-context-router/commit/1af45d936ad8de84dcec1dc6f82bfa084fc27b84))
* **router:** preserve outer quote indentation ([b239545](https://github.com/runkids/agents-context-router/commit/b2395455bdf8582c159142472e8ff4eee1630f1f))
* **router:** preserve physical quote depth for blocks ([cef9bf6](https://github.com/runkids/agents-context-router/commit/cef9bf62960774d3719b7cca88ef1cdc7566744a))
* **router:** recognize bare empty list items ([b4519c2](https://github.com/runkids/agents-context-router/commit/b4519c29c65364873f00ac170a87a4b2df6fe2e7))
* **router:** require whitespace before link titles ([8ad8a14](https://github.com/runkids/agents-context-router/commit/8ad8a14900664d7aebba1a93bf92a868ce2c36c4))
* **router:** respect list interruption rules ([fd22ced](https://github.com/runkids/agents-context-router/commit/fd22ced4b0121268f8f047cb0724869a83d30c5b))
* **router:** restrict destination escapes to punctuation ([5c48033](https://github.com/runkids/agents-context-router/commit/5c480337d4d754c6018b6fcd582cf71a054918a0))
* **router:** retain list indentation in nested quotes ([b0ed8f3](https://github.com/runkids/agents-context-router/commit/b0ed8f34158c4e8ac73835fbaf9edc03d809c893))
* **router:** stop reference titles at block boundaries ([5b373ec](https://github.com/runkids/agents-context-router/commit/5b373ec3001ee3296373b8ea0967744bd9f3742e))
* **router:** validate early reads and normalize link paths ([a6dd391](https://github.com/runkids/agents-context-router/commit/a6dd39109b5b1af57d406952075e6f34a5912401))
* **router:** validate router paths and title closers ([4590535](https://github.com/runkids/agents-context-router/commit/45905357f1d3bb6eaaad03c3e927577e47a806f7))


### Documentation

* specify initial release version ([53f03c9](https://github.com/runkids/agents-context-router/commit/53f03c97ee8cbcd90b6d256d294329a03df4eb8d))

## Changelog

Release entries are maintained by Release Please from Conventional Commits.
`0.0.0` is the unreleased bootstrap baseline, not a published release.
