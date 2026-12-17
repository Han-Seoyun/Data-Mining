---
name: data-evidence
description: DB 추출·물질 정체성과 원자료 근거를 검토할 때 사용한다. 
---

# data-evidence

입력: data/*.csv, data/evidence_manifest.csv. 출력: 원자료 출처 검토 및 누락 목록. 

각 DB 레코드의 ID, URL, 종, 실험 맥락, 조회일/버전을 확인한다. 해시 manifest는 출처 설명이 아니다. CAS/CID/ChEMBL ID의 정확 구조·염·혼합물·이성질체 후보를 구분한다. 현재 고정 추출은 오프라인 분석의 입력이다. 신규 조회 시 원본을 덮어쓰지 않고 조회 조건과 범위를 기록한다. skill/scripts/collection/original_update_neurotox_data.py는 [수업 자료와 발현 분석 입력](../../../data/upstream/README.md)을 읽는다. 외부 DB를 재조회할 때만 네트워크가 필요하다. 기말 보고서 재현은 저장된 추출본을 사용한다.

실행 순서와 상태 계약은 project-harness.md를 따른다.
