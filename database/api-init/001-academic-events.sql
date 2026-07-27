--
-- PostgreSQL database dump
--

\restrict fhbnyexKwpBBzsIzN0xJs6hUhhLTUUJPNdlJTKq1HG9WcrrNOMZWnDtbMIdadbR

-- Dumped from database version 16.14
-- Dumped by pg_dump version 16.14

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: academic_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.academic_events (
    calendar_type text NOT NULL,
    from_date date NOT NULL,
    to_date date NOT NULL,
    comment text NOT NULL
);


--
-- Data for Name: academic_events; Type: TABLE DATA; Schema: public; Owner: -
--

COPY public.academic_events (calendar_type, from_date, to_date, comment) FROM stdin;
undergraduate	2025-01-06	2025-02-27	1차 온라인 복학 신청
undergraduate	2025-01-06	2025-01-10	전과 및 재입학 신청
undergraduate	2025-01-06	2025-01-10	(등록 전) 1차 온라인 휴학 신청
undergraduate	2025-01-10	2025-01-14	조기졸업, 학사학위 취득유예 신청
undergraduate	2025-01-13	2025-01-15	복수, 융합, 연계 전공 신청
undergraduate	2025-01-20	2025-01-21	예비 수강신청 (장바구니)
undergraduate	2025-01-22	2025-01-24	재학생 본 수강신청
undergraduate	2025-02-10	2025-02-27	(등록 전) 2차 온라인 휴학 신청
undergraduate	2025-02-21	2025-02-21	2024학년도 전기 학위수여식
undergraduate	2025-02-24	2025-02-28	2025-1학기 재학생 등록기간
undergraduate	2025-02-28	2025-02-28	신입생 OT
undergraduate	2025-02-28	2025-02-28	신편입생 수강신청
undergraduate	2025-03-04	2025-03-28	(등록 후) 온라인 휴학 신청
undergraduate	2025-03-04	2025-03-04	신편입생 수강신청
undergraduate	2025-03-04	2025-03-04	1학기 개강
undergraduate	2025-03-04	2025-03-21	2차 온라인 복학 신청
undergraduate	2025-03-07	2025-03-10	재학생 수강신청 변경
undergraduate	2025-03-21	2025-03-21	복학 마감
undergraduate	2025-03-28	2025-03-28	휴학 마감
undergraduate	2025-03-29	2025-03-29	수업일수 1/4선
undergraduate	2025-03-31	2025-04-04	1차 수강철회
undergraduate	2025-04-07	2025-04-07	수업일수 1/3
undergraduate	2025-04-15	2025-04-15	개교기념일
undergraduate	2025-04-23	2025-04-29	1학기 중간시험
undergraduate	2025-04-25	2025-04-25	수업일수 1/2선
undergraduate	2025-05-07	2025-05-13	제1회 졸업 종합시험
undergraduate	2025-05-09	2025-05-15	2차 수강철회
undergraduate	2025-05-15	2025-05-15	수업일수 2/3선
undergraduate	2025-05-20	2025-05-22	한경체전(체육대회)
undergraduate	2025-06-02	2025-06-05	전공 배정 및 변경 신청
undergraduate	2025-06-11	2025-06-23	1학기 기말시험
undergraduate	2025-06-16	2025-06-20	복수, 부, 융합, 연계 전공 신청
undergraduate	2025-06-23	2025-06-23	종강
undergraduate	2025-06-23	2025-08-29	1차 온라인 복학 신청
undergraduate	2025-06-24	2025-07-14	하계 계절수업
undergraduate	2025-06-30	2025-07-04	전과 및 재입학 신청
undergraduate	2025-06-30	2025-08-29	(등록 전) 온라인 휴학 신청
undergraduate	2025-07-09	2025-07-11	조기졸업, 학사학위 취득유예 신청
undergraduate	2025-07-28	2025-07-29	예비 수강신청 (장바구니)
undergraduate	2025-07-30	2025-08-01	재학생 본 수강신청
undergraduate	2025-08-14	2025-08-14	2024학년도 후기 학위수여
undergraduate	2025-08-25	2025-08-29	2025-2학기 재학생 등록기간
undergraduate	2025-09-01	2025-09-01	2학기 개강
undergraduate	2025-09-01	2025-09-26	(등록후) 온라인 휴학 신청
undergraduate	2025-09-04	2025-09-05	재학생 수강신청 변경
undergraduate	2025-09-19	2025-09-19	복학 마감
undergraduate	2025-09-26	2025-09-26	수업일수 1/4선 (휴학 마감)
undergraduate	2025-09-26	2025-10-02	1차 수강철회
undergraduate	2025-10-01	2025-10-02	한경 대동제 (축제)
undergraduate	2025-10-10	2025-10-10	수업일수 1/3선
undergraduate	2025-10-13	2025-10-18	제2회 졸업 종합시험
undergraduate	2025-10-25	2025-10-31	2학기 중간시험
undergraduate	2025-10-28	2025-10-28	수업일수 1/2선
undergraduate	2025-11-10	2025-11-14	2차 수강철회
undergraduate	2025-11-14	2025-11-14	수업일수 2/3선
undergraduate	2025-12-01	2025-12-05	전공 배정 및 변경 신청
undergraduate	2025-12-13	2025-12-19	2학기 기말시험
undergraduate	2025-12-15	2025-12-19	복수, 부, 융합, 연계 전공 신청
undergraduate	2025-12-19	2025-12-19	종강
undergraduate	2025-12-22	2026-01-13	동계 계절수업
undergraduate	2025-12-22	2026-02-27	1차 온라인 복학 신청
undergraduate	2025-12-29	2026-02-27	(등록전) 온라인 휴학 신청
undergraduate	2026-01-05	2026-01-09	전과 및 재입학 신청
undergraduate	2026-01-09	2026-01-14	조기졸업, 학사학위 취득유예 신청
undergraduate	2026-01-20	2026-01-22	예비 수강신청 (장바구니)
undergraduate	2026-01-28	2026-01-30	재학생 본 수강신청
undergraduate	2026-02-20	2026-02-20	2025학년도 전기 학위수여식
undergraduate	2026-02-23	2026-02-27	2026-1학기 재학생 등록기간
undergraduate	2026-02-27	2026-02-27	신입생 오리엔테이션
undergraduate	2026-02-27	2026-02-27	신편입생 수강신청
undergraduate	2026-03-03	2026-03-20	2차(최종) 복학 신청
undergraduate	2026-03-03	2026-03-03	신편입생 수강신청
undergraduate	2026-03-03	2026-03-03	1학기 개강
undergraduate	2026-03-03	2026-03-27	2차(등록 후) 휴학 신청
undergraduate	2026-03-06	2026-03-09	재학생 수강신청 변경기간
undergraduate	2026-03-20	2026-03-20	최종 복학 마감
undergraduate	2026-03-27	2026-03-27	최종 휴학 마감
undergraduate	2026-03-28	2026-03-28	수업일수 1/4선
undergraduate	2026-03-30	2026-04-03	1차 수강철회 신청
undergraduate	2026-04-06	2026-04-06	수업일수 1/3선
undergraduate	2026-04-13	2026-04-17	복수·부·융합·연계전공 신청(1차)
undergraduate	2026-04-15	2026-04-15	개교기념일
undergraduate	2026-04-21	2026-04-27	1학기 중간시험
undergraduate	2026-04-24	2026-04-24	수업일수 1/2선
undergraduate	2026-05-06	2026-05-12	제1회 졸업종합시험
undergraduate	2026-05-07	2026-05-13	2차 수강철회
undergraduate	2026-05-13	2026-05-13	수업일수 2/3선
undergraduate	2026-05-19	2026-05-20	평택캠퍼스 학생 체육대회 및 소축제 행사
undergraduate	2026-05-26	2026-05-28	한경체전
undergraduate	2026-06-01	2026-06-05	전공 배정 및 변경 신청
undergraduate	2026-06-08	2026-06-12	복수·부·융합·연계전공 신청(2차)
undergraduate	2026-06-11	2026-06-22	1학기 기말시험
undergraduate	2026-06-22	2026-06-22	종강
undergraduate	2026-06-22	2026-08-28	1차 복학 신청
undergraduate	2026-06-22	2026-06-26	전과 및 재입학 신청
undergraduate	2026-06-23	2026-07-13	하계 계절수업
undergraduate	2026-06-29	2026-08-28	1차(등록 전) 휴학 신청
undergraduate	2026-07-08	2026-07-10	조기졸업, 학사학위취득유예 신청
undergraduate	2026-07-21	2026-07-23	예비 수강신청(장바구니)
undergraduate	2026-07-29	2026-07-31	본 수강신청
undergraduate	2026-08-18	2026-08-18	2025학년도 후기 학위수여식
undergraduate	2026-08-24	2026-08-28	2026-2학기 재학생 등록기간
undergraduate	2026-08-28	2026-08-28	1차 휴·복학 마감
undergraduate	2026-09-01	2026-09-01	2학기 개강
undergraduate	2026-09-01	2026-09-18	2차(최종) 복학 신청
undergraduate	2026-09-01	2026-09-30	2차(등록 후) 휴학 신청
undergraduate	2026-09-18	2026-09-18	최종 복학 마감
undergraduate	2026-09-30	2026-09-30	최종 휴학 마감
undergraduate	2026-09-30	2026-10-01	가을축제(백호대동제)
undergraduate	2026-09-30	2026-09-30	수업일수 1/4선
undergraduate	2026-10-12	2026-10-16	복수·부·융합·연계전공 신청(1차)
undergraduate	2026-10-12	2026-10-17	제2회 졸업종합시험
undergraduate	2026-10-20	2026-10-26	2학기 중간시험
undergraduate	2026-10-29	2026-10-29	수업일수 1/2선
undergraduate	2026-11-16	2026-11-16	수업일수 2/3선
undergraduate	2026-11-30	2026-12-04	전공 배정 및 변경 신청
undergraduate	2026-12-07	2026-12-11	복수·부·융합·연계전공 신청(2차)
undergraduate	2026-12-08	2026-12-21	2학기 기말시험
undergraduate	2026-12-21	2026-12-21	종강
undergraduate	2026-12-22	2027-02-26	1차(등록 전) 휴학 신청
undergraduate	2026-12-22	2027-02-26	1차 복학 신청
undergraduate	2026-12-22	2027-01-13	동계 계절수업
undergraduate	2027-01-04	2027-01-08	전과 및 재입학 신청
undergraduate	2027-01-08	2027-01-13	조기졸업, 학사학위취득유예 신청
undergraduate	2027-01-19	2027-01-21	예비 수강신청(장바구니)
undergraduate	2027-01-27	2027-01-29	본 수강신청
undergraduate	2027-02-19	2027-02-19	2026학년도 전기 학위수여식
undergraduate	2027-02-26	2027-02-26	1차 휴·복학 마감
graduate	2025-01-06	2025-01-10	석박사 학위청구논문 완성본 제출
graduate	2025-01-06	2025-01-10	재입학신청
graduate	2025-01-20	2025-01-24	재학생 1차 수강신청
graduate	2025-02-10	2025-02-14	2025-1학기 휴복학 신청
graduate	2025-02-21	2025-02-21	2024학년도 전기 학위수여식
graduate	2025-02-24	2025-02-28	2025-1학기 재학생 등록기간
graduate	2025-03-04	2025-03-04	1학기 개강
graduate	2025-03-04	2025-03-11	신입생 수강신청
graduate	2025-03-17	2025-03-21	1학기 학위종합시험 응시원 접수
graduate	2025-03-29	2025-03-29	수업일수 1/4선(휴‧복학 마감)
graduate	2025-03-31	2025-04-18	1학기 논문연구계획서 입력
graduate	2025-04-03	2025-04-11	1학기 학위종합시험
graduate	2025-04-07	2025-04-07	수업일수 1/3선
graduate	2025-04-15	2025-04-15	개교기념일
graduate	2025-04-25	2025-04-25	수업일수 1/2선
graduate	2025-05-02	2025-05-12	석·박사 학위청구논문 심사원 접수
graduate	2025-05-15	2025-05-15	수업일수 2/3선
graduate	2025-05-19	2025-05-23	석·박사 학위청구논문 예비심사
graduate	2025-06-04	2025-06-20	석·박사 학위청구논문 본심사
graduate	2025-06-20	2025-06-20	종강
graduate	2025-06-30	2025-07-04	재입학신청
graduate	2025-07-07	2025-07-11	석·박사 학위청구논문 완성본 제출
graduate	2025-07-30	2025-08-01	2학기 재학생 1차 수강신청
graduate	2025-08-11	2025-08-18	2학기 휴‧복학 신청
graduate	2025-08-14	2025-08-14	2024학년도 후기 학위수여
graduate	2025-08-25	2025-08-29	2025-2학기 재학생 등록기간
graduate	2025-09-01	2025-09-01	2학기 개강
graduate	2025-09-01	2025-09-03	신입생 수강신청
graduate	2025-09-08	2025-09-12	2학기 학위종합시험 응시원 접수
graduate	2025-09-22	2025-10-24	2학기 논문연구계획서 입력
graduate	2025-09-26	2025-09-26	수업일수 1/4선 (휴‧복학 마감)
graduate	2025-09-29	2025-10-15	2학기 학위종합시험
graduate	2025-10-10	2025-10-10	수업일수 1/3선
graduate	2025-10-27	2025-10-31	석·박사 학위청구논문 심사원 접수
graduate	2025-10-28	2025-10-28	수업일수 1/2선
graduate	2025-11-10	2025-11-14	석·박사 학위청구논문 예비심사
graduate	2025-11-14	2025-11-14	수업일수 2/3선
graduate	2025-11-24	2025-12-12	석·박사 학위청구논문 본심사
graduate	2025-12-19	2025-12-19	종강
graduate	2026-01-05	2026-01-09	재입학신청
graduate	2026-01-05	2026-01-09	석·박사 학위청구논문 완성본 제출
graduate	2026-02-02	2026-02-05	재학생 1차 수강신청
graduate	2026-02-09	2026-02-13	2026-1학기 휴‧복학 신청
graduate	2026-02-19	2026-02-23	재학생 2차 및 복학생 수강신청
graduate	2026-02-20	2026-02-20	2025학년도 전기 학위수여식
graduate	2026-02-23	2026-02-27	2026-1학기 재학생 등록기간
graduate	2026-02-25	2026-02-27	신입생 수강신청
graduate	2026-03-03	2026-03-03	1학기 개강
graduate	2026-03-16	2026-03-20	1학기 학위종합시험 응시원 접수
graduate	2026-03-28	2026-03-28	수업일수 1/4선(휴·복학 마감)
graduate	2026-03-30	2026-04-17	1학기 논문연구계획서 입력
graduate	2026-04-02	2026-04-10	1학기 학위종합시험
graduate	2026-04-06	2026-04-06	수업일수 1/3선
graduate	2026-04-15	2026-04-15	개교기념일
graduate	2026-04-24	2026-04-24	수업일수 1/2선
graduate	2026-05-04	2026-05-12	석.박사 학위청구논문 심사원 접수
graduate	2026-05-13	2026-05-13	수업일수 2/3선
graduate	2026-05-18	2026-05-22	석.박사 학위청구논문 예비심사
graduate	2026-06-04	2026-06-26	석.박사 학위청구논문 본심사
graduate	2026-06-20	2026-06-20	종강
graduate	2026-06-29	2026-07-03	전과 및 재입학신청
graduate	2026-07-06	2026-07-17	석.박사 학위청구논문 완성본 제출
graduate	2026-08-05	2026-08-07	2학기 재학생 1차 수강신청
graduate	2026-08-10	2026-08-17	2학기 휴·복학 신청
graduate	2026-08-18	2026-08-18	2025학년도 후기 학위수여식
graduate	2026-08-19	2026-08-21	2학기 재학생 2차 수강신청
graduate	2026-08-26	2026-08-26	신입생 수강신청
graduate	2026-09-01	2026-09-01	2학기 개강
graduate	2026-09-07	2026-09-11	2학기 학위종합시험 응시원 접수
graduate	2026-09-21	2026-10-23	2학기 논문연구계획서 입력
graduate	2026-09-28	2026-10-14	2학기 학위종합시험
graduate	2026-09-30	2026-09-30	수업일수 1/4선(휴·복학 마감)
graduate	2026-10-12	2026-10-12	수업일수 1/3선
graduate	2026-10-26	2026-10-30	석.박사 학위청구논문 심사원 접수
graduate	2026-10-29	2026-10-29	수업일수 1/2선
graduate	2026-11-09	2026-11-13	석.박사 학위청구논문 예비심사
graduate	2026-11-16	2026-11-16	수업일수 2/3선
graduate	2026-11-23	2026-12-28	석.박사 학위청구논문 본심사
graduate	2026-12-21	2026-12-21	종강
graduate	2027-01-04	2027-01-15	석.박사 학위청구논문 완성본 제출
graduate	2027-01-04	2027-01-08	전과 및 재입학 신청
graduate	2027-01-21	2027-02-05	우수논문 포상 대상자 추천
graduate	2027-02-01	2027-02-04	재학생 1차 수강신청
graduate	2027-02-10	2027-02-17	1학기 휴·복학 신청
graduate	2027-02-18	2027-02-22	재학생 2차 및 복학생 수강신청
graduate	2027-02-19	2027-02-19	2026학년도 전기 학위수여식
graduate	2027-02-24	2027-02-26	신입생 수강신청
\.


--
-- Name: idx_academic_events_comment; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_academic_events_comment ON public.academic_events USING btree (comment);


--
-- Name: idx_academic_events_type_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_academic_events_type_date ON public.academic_events USING btree (calendar_type, from_date, to_date);


--
-- PostgreSQL database dump complete
--

\unrestrict fhbnyexKwpBBzsIzN0xJs6hUhhLTUUJPNdlJTKq1HG9WcrrNOMZWnDtbMIdadbR

