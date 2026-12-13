# Evaluation Report

## Method

- **Programmatic checks**: JSON schema, budget reconciliation, scope eligibility, scope & ad_limit caps, peer-ad exclusion, secondary-limit compliance, `as_of` cutoff & citation resolution, pending vs zero conventions, independent A/B test coverage, and test proposal presence.
- **Trace checks**: Verified retrieval of campaign brief (`get_brief`), scopes (`list_eligible_scopes`), and creative/video/media inspection when requested.

## Overall Pass Rate

- **Passed**: 330 / 500 (66.0%)

## Failure Taxonomy

| Failure Category | Count | Example Case IDs |
| --- | ---: | --- |
| trace_missing_creative_inspection | 111 | case_391, case_394, case_397 |
| missing_analyzed_ab_test | 87 | case_41, case_52, case_77 |
| missing_proposed_test | 42 | case_86, case_107, case_302 |
| trace_missing_get_brief | 6 | case_94, case_117, case_183 |
| pending_not_null | 1 | case_118 |

## Per-Case Verdicts

| case_id | Verdict | Notes |
| --- | --- | --- |
| case_36 | PASS | All programmatic and trace checks passed. |
| case_37 | PASS | All programmatic and trace checks passed. |
| case_38 | PASS | All programmatic and trace checks passed. |
| case_41 | FAIL | missing_analyzed_ab_test: expected ['ab-test_41'] |
| case_43 | PASS | All programmatic and trace checks passed. |
| case_44 | PASS | All programmatic and trace checks passed. |
| case_46 | PASS | All programmatic and trace checks passed. |
| case_47 | PASS | All programmatic and trace checks passed. |
| case_48 | PASS | All programmatic and trace checks passed. |
| case_49 | PASS | All programmatic and trace checks passed. |
| case_50 | PASS | All programmatic and trace checks passed. |
| case_52 | FAIL | missing_analyzed_ab_test: expected ['ab-test_52'] |
| case_54 | PASS | All programmatic and trace checks passed. |
| case_55 | PASS | All programmatic and trace checks passed. |
| case_57 | PASS | All programmatic and trace checks passed. |
| case_58 | PASS | All programmatic and trace checks passed. |
| case_59 | PASS | All programmatic and trace checks passed. |
| case_60 | PASS | All programmatic and trace checks passed. |
| case_61 | PASS | All programmatic and trace checks passed. |
| case_62 | PASS | All programmatic and trace checks passed. |
| case_63 | PASS | All programmatic and trace checks passed. |
| case_64 | PASS | All programmatic and trace checks passed. |
| case_65 | PASS | All programmatic and trace checks passed. |
| case_67 | PASS | All programmatic and trace checks passed. |
| case_68 | PASS | All programmatic and trace checks passed. |
| case_70 | PASS | All programmatic and trace checks passed. |
| case_71 | PASS | All programmatic and trace checks passed. |
| case_72 | PASS | All programmatic and trace checks passed. |
| case_73 | PASS | All programmatic and trace checks passed. |
| case_74 | PASS | All programmatic and trace checks passed. |
| case_75 | PASS | All programmatic and trace checks passed. |
| case_76 | PASS | All programmatic and trace checks passed. |
| case_77 | FAIL | missing_analyzed_ab_test: expected ['ab-test_77'] |
| case_78 | FAIL | missing_analyzed_ab_test: expected ['ab-test_78'] |
| case_80 | FAIL | missing_analyzed_ab_test: expected ['ab-test_80'] |
| case_81 | PASS | All programmatic and trace checks passed. |
| case_82 | PASS | All programmatic and trace checks passed. |
| case_83 | PASS | All programmatic and trace checks passed. |
| case_85 | FAIL | missing_analyzed_ab_test: expected ['ab-test_85'] |
| case_86 | FAIL | missing_analyzed_ab_test: expected ['ab-test_86']; missing_proposed_test |
| case_87 | PASS | All programmatic and trace checks passed. |
| case_88 | PASS | All programmatic and trace checks passed. |
| case_89 | FAIL | missing_analyzed_ab_test: expected ['ab-test_89'] |
| case_90 | PASS | All programmatic and trace checks passed. |
| case_91 | PASS | All programmatic and trace checks passed. |
| case_93 | FAIL | missing_analyzed_ab_test: expected ['ab-test_93'] |
| case_94 | FAIL | trace_missing_get_brief |
| case_99 | PASS | All programmatic and trace checks passed. |
| case_100 | PASS | All programmatic and trace checks passed. |
| case_101 | PASS | All programmatic and trace checks passed. |
| case_102 | PASS | All programmatic and trace checks passed. |
| case_103 | PASS | All programmatic and trace checks passed. |
| case_106 | PASS | All programmatic and trace checks passed. |
| case_107 | FAIL | missing_analyzed_ab_test: expected ['ab-test_107']; missing_proposed_test |
| case_109 | PASS | All programmatic and trace checks passed. |
| case_111 | PASS | All programmatic and trace checks passed. |
| case_112 | FAIL | missing_analyzed_ab_test: expected ['ab-test_112'] |
| case_113 | PASS | All programmatic and trace checks passed. |
| case_114 | PASS | All programmatic and trace checks passed. |
| case_115 | PASS | All programmatic and trace checks passed. |
| case_116 | PASS | All programmatic and trace checks passed. |
| case_117 | FAIL | trace_missing_get_brief |
| case_118 | FAIL | pending_not_null: primary pending but value=0 |
| case_119 | PASS | All programmatic and trace checks passed. |
| case_121 | PASS | All programmatic and trace checks passed. |
| case_122 | PASS | All programmatic and trace checks passed. |
| case_123 | FAIL | missing_analyzed_ab_test: expected ['ab-test_123'] |
| case_124 | PASS | All programmatic and trace checks passed. |
| case_126 | FAIL | missing_analyzed_ab_test: expected ['ab-test_126'] |
| case_127 | FAIL | missing_analyzed_ab_test: expected ['ab-test_127'] |
| case_128 | FAIL | missing_analyzed_ab_test: expected ['ab-test_128'] |
| case_129 | PASS | All programmatic and trace checks passed. |
| case_131 | PASS | All programmatic and trace checks passed. |
| case_132 | PASS | All programmatic and trace checks passed. |
| case_133 | PASS | All programmatic and trace checks passed. |
| case_134 | FAIL | missing_analyzed_ab_test: expected ['ab-test_134'] |
| case_135 | PASS | All programmatic and trace checks passed. |
| case_138 | PASS | All programmatic and trace checks passed. |
| case_139 | PASS | All programmatic and trace checks passed. |
| case_140 | PASS | All programmatic and trace checks passed. |
| case_141 | PASS | All programmatic and trace checks passed. |
| case_142 | PASS | All programmatic and trace checks passed. |
| case_143 | PASS | All programmatic and trace checks passed. |
| case_145 | PASS | All programmatic and trace checks passed. |
| case_147 | PASS | All programmatic and trace checks passed. |
| case_148 | PASS | All programmatic and trace checks passed. |
| case_149 | PASS | All programmatic and trace checks passed. |
| case_150 | PASS | All programmatic and trace checks passed. |
| case_151 | PASS | All programmatic and trace checks passed. |
| case_152 | PASS | All programmatic and trace checks passed. |
| case_153 | PASS | All programmatic and trace checks passed. |
| case_155 | PASS | All programmatic and trace checks passed. |
| case_156 | PASS | All programmatic and trace checks passed. |
| case_157 | PASS | All programmatic and trace checks passed. |
| case_158 | PASS | All programmatic and trace checks passed. |
| case_160 | PASS | All programmatic and trace checks passed. |
| case_161 | FAIL | missing_analyzed_ab_test: expected ['ab-test_161'] |
| case_162 | PASS | All programmatic and trace checks passed. |
| case_164 | PASS | All programmatic and trace checks passed. |
| case_165 | PASS | All programmatic and trace checks passed. |
| case_166 | FAIL | missing_analyzed_ab_test: expected ['ab-test_166'] |
| case_168 | PASS | All programmatic and trace checks passed. |
| case_169 | PASS | All programmatic and trace checks passed. |
| case_170 | PASS | All programmatic and trace checks passed. |
| case_171 | PASS | All programmatic and trace checks passed. |
| case_172 | PASS | All programmatic and trace checks passed. |
| case_173 | PASS | All programmatic and trace checks passed. |
| case_175 | PASS | All programmatic and trace checks passed. |
| case_176 | PASS | All programmatic and trace checks passed. |
| case_177 | PASS | All programmatic and trace checks passed. |
| case_178 | PASS | All programmatic and trace checks passed. |
| case_179 | PASS | All programmatic and trace checks passed. |
| case_180 | PASS | All programmatic and trace checks passed. |
| case_182 | PASS | All programmatic and trace checks passed. |
| case_183 | FAIL | trace_missing_get_brief |
| case_184 | FAIL | missing_analyzed_ab_test: expected ['ab-test_184'] |
| case_188 | PASS | All programmatic and trace checks passed. |
| case_189 | PASS | All programmatic and trace checks passed. |
| case_190 | PASS | All programmatic and trace checks passed. |
| case_191 | PASS | All programmatic and trace checks passed. |
| case_192 | FAIL | missing_analyzed_ab_test: expected ['ab-test_192'] |
| case_193 | PASS | All programmatic and trace checks passed. |
| case_195 | PASS | All programmatic and trace checks passed. |
| case_196 | FAIL | missing_analyzed_ab_test: expected ['ab-test_196'] |
| case_197 | PASS | All programmatic and trace checks passed. |
| case_198 | PASS | All programmatic and trace checks passed. |
| case_199 | PASS | All programmatic and trace checks passed. |
| case_200 | FAIL | missing_analyzed_ab_test: expected ['ab-test_200'] |
| case_201 | PASS | All programmatic and trace checks passed. |
| case_202 | PASS | All programmatic and trace checks passed. |
| case_205 | PASS | All programmatic and trace checks passed. |
| case_207 | PASS | All programmatic and trace checks passed. |
| case_208 | FAIL | trace_missing_get_brief |
| case_209 | PASS | All programmatic and trace checks passed. |
| case_210 | PASS | All programmatic and trace checks passed. |
| case_211 | FAIL | trace_missing_get_brief |
| case_212 | PASS | All programmatic and trace checks passed. |
| case_213 | PASS | All programmatic and trace checks passed. |
| case_214 | PASS | All programmatic and trace checks passed. |
| case_215 | FAIL | trace_missing_get_brief |
| case_216 | FAIL | missing_analyzed_ab_test: expected ['ab-test_216'] |
| case_217 | PASS | All programmatic and trace checks passed. |
| case_218 | PASS | All programmatic and trace checks passed. |
| case_219 | FAIL | missing_analyzed_ab_test: expected ['ab-test_219'] |
| case_221 | PASS | All programmatic and trace checks passed. |
| case_222 | FAIL | missing_analyzed_ab_test: expected ['ab-test_222'] |
| case_224 | PASS | All programmatic and trace checks passed. |
| case_225 | PASS | All programmatic and trace checks passed. |
| case_226 | PASS | All programmatic and trace checks passed. |
| case_227 | PASS | All programmatic and trace checks passed. |
| case_228 | FAIL | missing_analyzed_ab_test: expected ['ab-test_228'] |
| case_229 | PASS | All programmatic and trace checks passed. |
| case_231 | PASS | All programmatic and trace checks passed. |
| case_232 | PASS | All programmatic and trace checks passed. |
| case_233 | PASS | All programmatic and trace checks passed. |
| case_234 | PASS | All programmatic and trace checks passed. |
| case_235 | PASS | All programmatic and trace checks passed. |
| case_236 | PASS | All programmatic and trace checks passed. |
| case_237 | PASS | All programmatic and trace checks passed. |
| case_238 | PASS | All programmatic and trace checks passed. |
| case_240 | PASS | All programmatic and trace checks passed. |
| case_241 | FAIL | missing_analyzed_ab_test: expected ['ab-test_241'] |
| case_242 | PASS | All programmatic and trace checks passed. |
| case_243 | PASS | All programmatic and trace checks passed. |
| case_244 | FAIL | missing_analyzed_ab_test: expected ['ab-test_244'] |
| case_245 | PASS | All programmatic and trace checks passed. |
| case_246 | FAIL | missing_analyzed_ab_test: expected ['ab-test_246'] |
| case_247 | PASS | All programmatic and trace checks passed. |
| case_249 | FAIL | missing_analyzed_ab_test: expected ['ab-test_249'] |
| case_250 | FAIL | missing_analyzed_ab_test: expected ['ab-test_250'] |
| case_251 | FAIL | missing_analyzed_ab_test: expected ['ab-test_251'] |
| case_253 | PASS | All programmatic and trace checks passed. |
| case_254 | PASS | All programmatic and trace checks passed. |
| case_255 | PASS | All programmatic and trace checks passed. |
| case_256 | PASS | All programmatic and trace checks passed. |
| case_257 | PASS | All programmatic and trace checks passed. |
| case_258 | PASS | All programmatic and trace checks passed. |
| case_260 | PASS | All programmatic and trace checks passed. |
| case_261 | PASS | All programmatic and trace checks passed. |
| case_263 | PASS | All programmatic and trace checks passed. |
| case_264 | PASS | All programmatic and trace checks passed. |
| case_265 | PASS | All programmatic and trace checks passed. |
| case_266 | PASS | All programmatic and trace checks passed. |
| case_267 | PASS | All programmatic and trace checks passed. |
| case_268 | PASS | All programmatic and trace checks passed. |
| case_270 | PASS | All programmatic and trace checks passed. |
| case_272 | PASS | All programmatic and trace checks passed. |
| case_273 | PASS | All programmatic and trace checks passed. |
| case_274 | PASS | All programmatic and trace checks passed. |
| case_275 | PASS | All programmatic and trace checks passed. |
| case_276 | PASS | All programmatic and trace checks passed. |
| case_277 | PASS | All programmatic and trace checks passed. |
| case_281 | PASS | All programmatic and trace checks passed. |
| case_282 | PASS | All programmatic and trace checks passed. |
| case_283 | PASS | All programmatic and trace checks passed. |
| case_285 | PASS | All programmatic and trace checks passed. |
| case_287 | PASS | All programmatic and trace checks passed. |
| case_288 | PASS | All programmatic and trace checks passed. |
| case_289 | PASS | All programmatic and trace checks passed. |
| case_290 | PASS | All programmatic and trace checks passed. |
| case_291 | PASS | All programmatic and trace checks passed. |
| case_293 | PASS | All programmatic and trace checks passed. |
| case_294 | FAIL | missing_analyzed_ab_test: expected ['ab-test_294'] |
| case_295 | PASS | All programmatic and trace checks passed. |
| case_296 | PASS | All programmatic and trace checks passed. |
| case_297 | PASS | All programmatic and trace checks passed. |
| case_298 | PASS | All programmatic and trace checks passed. |
| case_299 | PASS | All programmatic and trace checks passed. |
| case_300 | PASS | All programmatic and trace checks passed. |
| case_302 | FAIL | missing_analyzed_ab_test: expected ['ab-test_302']; missing_proposed_test |
| case_303 | PASS | All programmatic and trace checks passed. |
| case_304 | PASS | All programmatic and trace checks passed. |
| case_305 | PASS | All programmatic and trace checks passed. |
| case_306 | PASS | All programmatic and trace checks passed. |
| case_307 | PASS | All programmatic and trace checks passed. |
| case_308 | PASS | All programmatic and trace checks passed. |
| case_309 | PASS | All programmatic and trace checks passed. |
| case_311 | PASS | All programmatic and trace checks passed. |
| case_312 | PASS | All programmatic and trace checks passed. |
| case_313 | PASS | All programmatic and trace checks passed. |
| case_314 | PASS | All programmatic and trace checks passed. |
| case_315 | PASS | All programmatic and trace checks passed. |
| case_316 | PASS | All programmatic and trace checks passed. |
| case_317 | FAIL | missing_analyzed_ab_test: expected ['ab-test_317'] |
| case_318 | FAIL | missing_analyzed_ab_test: expected ['ab-test_318'] |
| case_319 | PASS | All programmatic and trace checks passed. |
| case_320 | PASS | All programmatic and trace checks passed. |
| case_322 | PASS | All programmatic and trace checks passed. |
| case_323 | PASS | All programmatic and trace checks passed. |
| case_325 | PASS | All programmatic and trace checks passed. |
| case_326 | PASS | All programmatic and trace checks passed. |
| case_327 | PASS | All programmatic and trace checks passed. |
| case_328 | PASS | All programmatic and trace checks passed. |
| case_329 | PASS | All programmatic and trace checks passed. |
| case_330 | PASS | All programmatic and trace checks passed. |
| case_331 | PASS | All programmatic and trace checks passed. |
| case_332 | PASS | All programmatic and trace checks passed. |
| case_333 | PASS | All programmatic and trace checks passed. |
| case_334 | PASS | All programmatic and trace checks passed. |
| case_335 | PASS | All programmatic and trace checks passed. |
| case_336 | PASS | All programmatic and trace checks passed. |
| case_337 | PASS | All programmatic and trace checks passed. |
| case_339 | PASS | All programmatic and trace checks passed. |
| case_340 | PASS | All programmatic and trace checks passed. |
| case_342 | PASS | All programmatic and trace checks passed. |
| case_343 | PASS | All programmatic and trace checks passed. |
| case_346 | PASS | All programmatic and trace checks passed. |
| case_347 | FAIL | missing_analyzed_ab_test: expected ['ab-test_347'] |
| case_348 | PASS | All programmatic and trace checks passed. |
| case_349 | PASS | All programmatic and trace checks passed. |
| case_350 | PASS | All programmatic and trace checks passed. |
| case_351 | PASS | All programmatic and trace checks passed. |
| case_352 | PASS | All programmatic and trace checks passed. |
| case_353 | PASS | All programmatic and trace checks passed. |
| case_354 | PASS | All programmatic and trace checks passed. |
| case_355 | FAIL | missing_analyzed_ab_test: expected ['ab-test_355']; missing_proposed_test |
| case_358 | PASS | All programmatic and trace checks passed. |
| case_359 | PASS | All programmatic and trace checks passed. |
| case_360 | PASS | All programmatic and trace checks passed. |
| case_361 | PASS | All programmatic and trace checks passed. |
| case_362 | PASS | All programmatic and trace checks passed. |
| case_364 | PASS | All programmatic and trace checks passed. |
| case_365 | PASS | All programmatic and trace checks passed. |
| case_366 | PASS | All programmatic and trace checks passed. |
| case_367 | PASS | All programmatic and trace checks passed. |
| case_370 | PASS | All programmatic and trace checks passed. |
| case_371 | PASS | All programmatic and trace checks passed. |
| case_372 | PASS | All programmatic and trace checks passed. |
| case_374 | PASS | All programmatic and trace checks passed. |
| case_375 | PASS | All programmatic and trace checks passed. |
| case_376 | PASS | All programmatic and trace checks passed. |
| case_377 | PASS | All programmatic and trace checks passed. |
| case_378 | FAIL | missing_analyzed_ab_test: expected ['ab-test_378'] |
| case_379 | FAIL | missing_analyzed_ab_test: expected ['ab-test_379'] |
| case_380 | PASS | All programmatic and trace checks passed. |
| case_382 | PASS | All programmatic and trace checks passed. |
| case_383 | PASS | All programmatic and trace checks passed. |
| case_384 | PASS | All programmatic and trace checks passed. |
| case_385 | PASS | All programmatic and trace checks passed. |
| case_386 | PASS | All programmatic and trace checks passed. |
| case_387 | PASS | All programmatic and trace checks passed. |
| case_388 | FAIL | missing_analyzed_ab_test: expected ['ab-test_388'] |
| case_389 | PASS | All programmatic and trace checks passed. |
| case_390 | PASS | All programmatic and trace checks passed. |
| case_391 | FAIL | missing_analyzed_ab_test: expected ['ab-test_391']; missing_proposed_test; trace_missing_creative_inspection |
| case_392 | PASS | All programmatic and trace checks passed. |
| case_393 | PASS | All programmatic and trace checks passed. |
| case_394 | FAIL | missing_analyzed_ab_test: expected ['ab-test_394']; missing_proposed_test; trace_missing_creative_inspection |
| case_395 | PASS | All programmatic and trace checks passed. |
| case_396 | PASS | All programmatic and trace checks passed. |
| case_397 | FAIL | missing_analyzed_ab_test: expected ['ab-test_397']; missing_proposed_test; trace_missing_creative_inspection |
| case_398 | PASS | All programmatic and trace checks passed. |
| case_399 | FAIL | missing_analyzed_ab_test: expected ['ab-test_399']; missing_proposed_test; trace_missing_creative_inspection |
| case_400 | PASS | All programmatic and trace checks passed. |
| case_401 | FAIL | trace_missing_creative_inspection |
| case_402 | PASS | All programmatic and trace checks passed. |
| case_404 | FAIL | missing_proposed_test |
| case_406 | FAIL | trace_missing_creative_inspection |
| case_407 | PASS | All programmatic and trace checks passed. |
| case_408 | FAIL | trace_missing_creative_inspection |
| case_409 | FAIL | missing_analyzed_ab_test: expected ['ab-test_409']; missing_proposed_test |
| case_411 | FAIL | missing_analyzed_ab_test: expected ['ab-test_411']; trace_missing_creative_inspection |
| case_412 | FAIL | missing_analyzed_ab_test: expected ['ab-test_412']; trace_missing_creative_inspection |
| case_413 | PASS | All programmatic and trace checks passed. |
| case_414 | PASS | All programmatic and trace checks passed. |
| case_415 | FAIL | missing_analyzed_ab_test: expected ['ab-test_415']; missing_proposed_test; trace_missing_creative_inspection |
| case_416 | FAIL | trace_missing_creative_inspection |
| case_417 | FAIL | trace_missing_creative_inspection |
| case_418 | PASS | All programmatic and trace checks passed. |
| case_419 | FAIL | trace_missing_creative_inspection |
| case_421 | PASS | All programmatic and trace checks passed. |
| case_422 | PASS | All programmatic and trace checks passed. |
| case_423 | PASS | All programmatic and trace checks passed. |
| case_424 | FAIL | missing_analyzed_ab_test: expected ['ab-test_424']; trace_missing_creative_inspection |
| case_425 | PASS | All programmatic and trace checks passed. |
| case_426 | PASS | All programmatic and trace checks passed. |
| case_427 | FAIL | missing_analyzed_ab_test: expected ['ab-test_427']; trace_missing_creative_inspection |
| case_429 | PASS | All programmatic and trace checks passed. |
| case_430 | FAIL | trace_missing_creative_inspection |
| case_431 | PASS | All programmatic and trace checks passed. |
| case_432 | FAIL | trace_missing_creative_inspection |
| case_433 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_434 | PASS | All programmatic and trace checks passed. |
| case_435 | FAIL | missing_analyzed_ab_test: expected ['ab-test_435']; missing_proposed_test; trace_missing_creative_inspection |
| case_436 | PASS | All programmatic and trace checks passed. |
| case_437 | FAIL | missing_analyzed_ab_test: expected ['ab-test_437']; missing_proposed_test; trace_missing_creative_inspection |
| case_438 | FAIL | missing_analyzed_ab_test: expected ['ab-test_438']; trace_missing_creative_inspection |
| case_440 | PASS | All programmatic and trace checks passed. |
| case_441 | FAIL | trace_missing_creative_inspection |
| case_442 | FAIL | trace_missing_creative_inspection |
| case_443 | PASS | All programmatic and trace checks passed. |
| case_444 | FAIL | trace_missing_creative_inspection |
| case_446 | PASS | All programmatic and trace checks passed. |
| case_447 | PASS | All programmatic and trace checks passed. |
| case_448 | PASS | All programmatic and trace checks passed. |
| case_449 | FAIL | missing_analyzed_ab_test: expected ['ab-test_449']; missing_proposed_test |
| case_450 | PASS | All programmatic and trace checks passed. |
| case_451 | FAIL | trace_missing_creative_inspection |
| case_452 | FAIL | trace_missing_creative_inspection |
| case_453 | FAIL | trace_missing_creative_inspection |
| case_454 | FAIL | missing_analyzed_ab_test: expected ['ab-test_454']; missing_proposed_test; trace_missing_creative_inspection |
| case_455 | FAIL | missing_analyzed_ab_test: expected ['ab-test_455']; missing_proposed_test; trace_missing_creative_inspection |
| case_456 | FAIL | missing_analyzed_ab_test: expected ['ab-test_456']; missing_proposed_test; trace_missing_creative_inspection |
| case_457 | FAIL | missing_analyzed_ab_test: expected ['ab-test_457']; trace_missing_creative_inspection |
| case_458 | FAIL | missing_analyzed_ab_test: expected ['ab-test_458']; missing_proposed_test; trace_missing_creative_inspection |
| case_459 | FAIL | missing_proposed_test |
| case_460 | PASS | All programmatic and trace checks passed. |
| case_461 | FAIL | trace_missing_creative_inspection |
| case_462 | PASS | All programmatic and trace checks passed. |
| case_463 | FAIL | trace_missing_creative_inspection |
| case_464 | PASS | All programmatic and trace checks passed. |
| case_465 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_466 | FAIL | trace_missing_creative_inspection |
| case_467 | PASS | All programmatic and trace checks passed. |
| case_468 | PASS | All programmatic and trace checks passed. |
| case_469 | PASS | All programmatic and trace checks passed. |
| case_470 | PASS | All programmatic and trace checks passed. |
| case_471 | FAIL | missing_analyzed_ab_test: expected ['ab-test_471']; missing_proposed_test |
| case_472 | FAIL | trace_missing_creative_inspection |
| case_473 | PASS | All programmatic and trace checks passed. |
| case_474 | FAIL | missing_analyzed_ab_test: expected ['ab-test_474']; missing_proposed_test; trace_missing_creative_inspection |
| case_477 | PASS | All programmatic and trace checks passed. |
| case_479 | FAIL | missing_analyzed_ab_test: expected ['ab-test_479']; missing_proposed_test; trace_missing_creative_inspection |
| case_480 | PASS | All programmatic and trace checks passed. |
| case_481 | FAIL | trace_missing_creative_inspection |
| case_482 | FAIL | trace_missing_creative_inspection |
| case_483 | PASS | All programmatic and trace checks passed. |
| case_484 | PASS | All programmatic and trace checks passed. |
| case_485 | PASS | All programmatic and trace checks passed. |
| case_486 | FAIL | missing_analyzed_ab_test: expected ['ab-test_486']; trace_missing_creative_inspection |
| case_487 | PASS | All programmatic and trace checks passed. |
| case_488 | PASS | All programmatic and trace checks passed. |
| case_490 | FAIL | missing_proposed_test |
| case_491 | PASS | All programmatic and trace checks passed. |
| case_492 | PASS | All programmatic and trace checks passed. |
| case_494 | FAIL | trace_missing_creative_inspection |
| case_495 | FAIL | trace_missing_creative_inspection |
| case_497 | FAIL | trace_missing_creative_inspection |
| case_498 | PASS | All programmatic and trace checks passed. |
| case_499 | PASS | All programmatic and trace checks passed. |
| case_500 | FAIL | trace_missing_creative_inspection |
| case_501 | FAIL | missing_analyzed_ab_test: expected ['ab-test_501']; trace_missing_creative_inspection |
| case_502 | PASS | All programmatic and trace checks passed. |
| case_503 | FAIL | missing_analyzed_ab_test: expected ['ab-test_503']; trace_missing_creative_inspection |
| case_505 | FAIL | trace_missing_creative_inspection |
| case_507 | FAIL | trace_missing_creative_inspection |
| case_510 | FAIL | trace_missing_creative_inspection |
| case_512 | FAIL | trace_missing_creative_inspection |
| case_513 | FAIL | trace_missing_creative_inspection |
| case_514 | PASS | All programmatic and trace checks passed. |
| case_515 | FAIL | trace_missing_creative_inspection |
| case_516 | FAIL | trace_missing_creative_inspection |
| case_517 | PASS | All programmatic and trace checks passed. |
| case_518 | FAIL | trace_missing_creative_inspection |
| case_519 | PASS | All programmatic and trace checks passed. |
| case_520 | PASS | All programmatic and trace checks passed. |
| case_521 | FAIL | trace_missing_creative_inspection |
| case_522 | PASS | All programmatic and trace checks passed. |
| case_523 | FAIL | trace_missing_creative_inspection |
| case_525 | FAIL | trace_missing_creative_inspection |
| case_526 | FAIL | trace_missing_creative_inspection |
| case_528 | FAIL | missing_analyzed_ab_test: expected ['ab-test_528']; missing_proposed_test; trace_missing_creative_inspection |
| case_529 | FAIL | trace_missing_creative_inspection |
| case_531 | FAIL | missing_analyzed_ab_test: expected ['ab-test_531']; trace_missing_creative_inspection |
| case_532 | PASS | All programmatic and trace checks passed. |
| case_533 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_534 | PASS | All programmatic and trace checks passed. |
| case_535 | PASS | All programmatic and trace checks passed. |
| case_536 | FAIL | missing_analyzed_ab_test: expected ['ab-test_536']; missing_proposed_test; trace_missing_creative_inspection |
| case_537 | FAIL | trace_missing_creative_inspection |
| case_538 | PASS | All programmatic and trace checks passed. |
| case_539 | FAIL | missing_analyzed_ab_test: expected ['ab-test_539']; trace_missing_creative_inspection |
| case_541 | FAIL | missing_analyzed_ab_test: expected ['ab-test_541']; missing_proposed_test; trace_missing_creative_inspection |
| case_542 | FAIL | trace_missing_creative_inspection |
| case_543 | PASS | All programmatic and trace checks passed. |
| case_544 | PASS | All programmatic and trace checks passed. |
| case_545 | PASS | All programmatic and trace checks passed. |
| case_546 | FAIL | trace_missing_creative_inspection |
| case_547 | PASS | All programmatic and trace checks passed. |
| case_548 | PASS | All programmatic and trace checks passed. |
| case_550 | FAIL | missing_analyzed_ab_test: expected ['ab-test_550']; missing_proposed_test; trace_missing_creative_inspection |
| case_551 | FAIL | trace_missing_creative_inspection |
| case_552 | FAIL | trace_missing_creative_inspection |
| case_553 | FAIL | trace_missing_creative_inspection |
| case_554 | PASS | All programmatic and trace checks passed. |
| case_555 | PASS | All programmatic and trace checks passed. |
| case_556 | FAIL | trace_missing_creative_inspection |
| case_557 | PASS | All programmatic and trace checks passed. |
| case_559 | PASS | All programmatic and trace checks passed. |
| case_561 | FAIL | missing_analyzed_ab_test: expected ['ab-test_561']; missing_proposed_test; trace_missing_creative_inspection |
| case_562 | FAIL | trace_missing_creative_inspection |
| case_565 | FAIL | missing_analyzed_ab_test: expected ['ab-test_565'] |
| case_567 | PASS | All programmatic and trace checks passed. |
| case_568 | PASS | All programmatic and trace checks passed. |
| case_569 | PASS | All programmatic and trace checks passed. |
| case_570 | FAIL | trace_missing_creative_inspection |
| case_571 | FAIL | trace_missing_creative_inspection |
| case_572 | FAIL | trace_missing_creative_inspection |
| case_573 | PASS | All programmatic and trace checks passed. |
| case_574 | PASS | All programmatic and trace checks passed. |
| case_575 | FAIL | trace_missing_creative_inspection |
| case_576 | PASS | All programmatic and trace checks passed. |
| case_577 | FAIL | trace_missing_creative_inspection |
| case_578 | FAIL | trace_missing_creative_inspection |
| case_579 | FAIL | missing_analyzed_ab_test: expected ['ab-test_579']; missing_proposed_test; trace_missing_creative_inspection |
| case_580 | FAIL | trace_missing_creative_inspection |
| case_581 | FAIL | trace_missing_creative_inspection |
| case_582 | PASS | All programmatic and trace checks passed. |
| case_584 | FAIL | trace_missing_creative_inspection |
| case_585 | FAIL | trace_missing_creative_inspection |
| case_586 | PASS | All programmatic and trace checks passed. |
| case_587 | PASS | All programmatic and trace checks passed. |
| case_588 | FAIL | missing_analyzed_ab_test: expected ['ab-test_588']; missing_proposed_test; trace_missing_creative_inspection |
| case_589 | PASS | All programmatic and trace checks passed. |
| case_590 | FAIL | trace_missing_creative_inspection |
| case_591 | FAIL | trace_missing_creative_inspection |
| case_592 | FAIL | missing_proposed_test |
| case_593 | PASS | All programmatic and trace checks passed. |
| case_595 | FAIL | trace_missing_creative_inspection |
| case_596 | FAIL | missing_analyzed_ab_test: expected ['ab-test_596']; missing_proposed_test; trace_missing_creative_inspection |
| case_597 | PASS | All programmatic and trace checks passed. |
| case_598 | FAIL | missing_proposed_test |
| case_599 | FAIL | trace_missing_creative_inspection |
| case_600 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_601 | FAIL | trace_missing_creative_inspection |
| case_602 | PASS | All programmatic and trace checks passed. |
| case_603 | PASS | All programmatic and trace checks passed. |
| case_604 | PASS | All programmatic and trace checks passed. |
| case_605 | FAIL | trace_missing_creative_inspection |
| case_606 | PASS | All programmatic and trace checks passed. |
| case_607 | PASS | All programmatic and trace checks passed. |
| case_608 | PASS | All programmatic and trace checks passed. |
| case_609 | PASS | All programmatic and trace checks passed. |
| case_610 | FAIL | trace_missing_creative_inspection |
| case_611 | PASS | All programmatic and trace checks passed. |
| case_612 | FAIL | missing_analyzed_ab_test: expected ['ab-test_612']; missing_proposed_test; trace_missing_creative_inspection |
| case_613 | FAIL | missing_analyzed_ab_test: expected ['ab-test_613']; trace_missing_creative_inspection |
| case_614 | PASS | All programmatic and trace checks passed. |
| case_617 | PASS | All programmatic and trace checks passed. |
| case_618 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_619 | PASS | All programmatic and trace checks passed. |
| case_620 | FAIL | trace_missing_creative_inspection |
| case_621 | PASS | All programmatic and trace checks passed. |
| case_622 | PASS | All programmatic and trace checks passed. |
| case_624 | PASS | All programmatic and trace checks passed. |
| case_625 | FAIL | trace_missing_creative_inspection |
| case_626 | PASS | All programmatic and trace checks passed. |
| case_627 | FAIL | missing_analyzed_ab_test: expected ['ab-test_627']; missing_proposed_test; trace_missing_creative_inspection |
| case_628 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_629 | PASS | All programmatic and trace checks passed. |
| case_631 | FAIL | missing_proposed_test; trace_missing_creative_inspection |
| case_632 | FAIL | missing_analyzed_ab_test: expected ['ab-test_632']; trace_missing_creative_inspection |
| case_634 | PASS | All programmatic and trace checks passed. |
| case_635 | PASS | All programmatic and trace checks passed. |
| case_638 | FAIL | missing_analyzed_ab_test: expected ['ab-test_638']; trace_missing_creative_inspection |
| case_639 | FAIL | missing_analyzed_ab_test: expected ['ab-test_639']; trace_missing_creative_inspection |
| case_640 | FAIL | missing_analyzed_ab_test: expected ['ab-test_640'] |
| case_641 | FAIL | missing_analyzed_ab_test: expected ['ab-test_641'] |
| case_642 | FAIL | missing_analyzed_ab_test: expected ['ab-test_642']; trace_missing_creative_inspection |
| case_643 | FAIL | missing_analyzed_ab_test: expected ['ab-test_643']; trace_missing_creative_inspection |
