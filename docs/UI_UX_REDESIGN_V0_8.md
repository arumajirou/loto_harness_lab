# UI/UX Redesign v0.8.0

## 目的

CLI中心だったハーネス操作をWebAppのボタンから実行できるようにし、空タブやプレースホルダーを削減する。

## 追加ページ

- Action Center / 全機能ボタン操作
- Research Radar / ハーネス研究・リポジトリ調査
- App Audit / 空タブ・UI品質監査

## 改修ページ

- Models: WebAppからmodel-runを実行し、費用対効果分析を表示
- Forecast Accuracy: analyze-forecastの導線と結果表示
- Prompt Context Lab: context bundle生成とmodel-run実行
- Research: research-radarの表示
- Reports: レポート生成ボタンとHTML/Markdown表示

## 設計方針

- すべての空データ画面に「次に押すボタン」または「実行コマンド」を表示する。
- 重い処理はボタンから開始できるが、結果はruns/reportsに保存して再利用する。
- 証跡は JSON / CSV / HTML / MMD / SVG / PNG / trace.zip として保存する。
