module temdcu_dp0_1_shrunk (
    in0,
    in1,
    out1,
    out0
);
    input  in0;
    input  in1;
    output out0;
    output out1;

    INVD1BWP7T g1 (.I(in0), .ZN(out0));
    XOR2D1BWP7THVT g2 (.A1(in0), .A2(in1), .Z(out1));
    
endmodule


module temdcu_dp0_2_shrunk (
    in0,
    in1,
    out1,
    out0
);
    input  in0;
    input  in1;
    output out0;
    output out1;

    BUFFD1BWP7T g3 (.I(in0), .Z(out0));
    ND2D1BWP7THVT g4 (.A1(in0), .A2(in1), .ZN(out1));

endmodule


module temdcu_dp0_3_shrunk (
    in0,
    out0
);
    input  in0;
    output out0;

    BUFFD1BWP7T g5 (.I(in0), .Z(out0));
endmodule


module temdcu_dp0_4_shrunk (
    in0,
    out0
);
    input  in0;
    output out0;

    INVD1BWP7T g6 (.I(in0), .ZN(out0));
endmodule



// =====================================================
// EXTRA MODULE (NOT USED BY TOP)
// =====================================================
module debug_helper_block (
    input  dbg_in0,
    input  dbg_in1,
    output dbg_out
);

    wire tmp;

    XOR2D1BWP7THVT g100 (.A1(dbg_in0), .A2(dbg_in1), .Z(tmp));
    INVD1BWP7T     g101 (.I(tmp), .ZN(dbg_out));

endmodule
// =====================================================



module top_temdcu_dp (
    top_in0,
    top_in1,
    top_in2,
    top_in3,
    top_in4,
    top_in5,
    top_out0,
    top_out1,
    top_out2,
    top_out3,
    top_out4,
    top_out5
);

    input  top_in0, top_in1, top_in2, top_in3, top_in4, top_in5;
    output top_out0, top_out1, top_out2, top_out3, top_out4, top_out5;

    wire a0,a1,a2,a3,a4,a5;
    wire b0,b1,b2,b3,b4,b5;
    wire c0,c1,c2,c3,c4,c5;
    wire d0,d1,d2,d3,d4,d5;

    wire e0,e1,e2,e3,e4,e5;

    //---------------- Stage 1 ----------------
    temdcu_dp0_1_shrunk U1 (.in0(top_in0), .in1(top_in1), .out0(a0), .out1(a1));
    temdcu_dp0_1_shrunk U2 (.in0(top_in2), .in1(top_in3), .out0(a2), .out1(a3));
    temdcu_dp0_1_shrunk U3 (.in0(top_in4), .in1(top_in5), .out0(a4), .out1(a5));

    //---------------- Stage 2 ----------------
    temdcu_dp0_2_shrunk U4 (.in0(a0), .in1(a1), .out0(b0), .out1(b1));
    temdcu_dp0_2_shrunk U5 (.in0(a2), .in1(a3), .out0(b2), .out1(b3));
    temdcu_dp0_2_shrunk U6 (.in0(a4), .in1(a5), .out0(b4), .out1(b5));

    //---------------- Cross mixing ----------------
    temdcu_dp0_2_shrunk U7 (.in0(b0), .in1(b3), .out0(c0), .out1(c1));
    temdcu_dp0_2_shrunk U8 (.in0(b2), .in1(b5), .out0(c2), .out1(c3));
    temdcu_dp0_2_shrunk U9 (.in0(b4), .in1(b1), .out0(c4), .out1(c5));

    //---------------- Fanout ----------------
    temdcu_dp0_2_shrunk U20 (.in0(c0), .in1(c4), .out0(e0), .out1(e1));
    temdcu_dp0_2_shrunk U21 (.in0(c0), .in1(c2), .out0(e2), .out1(e3));

    //---------------- Reconvergence ----------------
    XOR2D1BWP7THVT R0 (.A1(e0), .A2(e2), .Z(d0));
    XOR2D1BWP7THVT R1 (.A1(e1), .A2(e3), .Z(d1));

    temdcu_dp0_2_shrunk U17 (.in0(c1), .in1(c4), .out0(d2), .out1(d3));
    temdcu_dp0_2_shrunk U18 (.in0(c3), .in1(c5), .out0(d4), .out1(d5));

    //---------------- Final stage ----------------
    temdcu_dp0_3_shrunk U10 (.in0(d0), .out0(top_out0));
    temdcu_dp0_3_shrunk U11 (.in0(d1), .out0(top_out1));
    temdcu_dp0_3_shrunk U12 (.in0(d2), .out0(top_out2));

    temdcu_dp0_4_shrunk U13 (.in0(d3), .out0(top_out3));
    temdcu_dp0_4_shrunk U14 (.in0(d4), .out0(top_out4));
    temdcu_dp0_4_shrunk U15 (.in0(d5), .out0(top_out5));

endmodule